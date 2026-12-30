"""Offline synthetic tests for IBKR Flex v3, expiry-safe manual holdings, and public FX."""

import json
import stat
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path

import httpx
import pytest
from app.catalog import for_account
from app.config import (
    Account,
    ConfigError,
    ManualHolding,
    load_config,
    load_manual_holdings_file,
    save_manual_holdings_file,
)
from app.dashboard import (
    holding_groups,
    manual_holding_pricing_map,
    manual_holding_state,
    render_portfolio,
)
from app.fx import FX_FILENAME, fetch_public_fx_rates, load_fx_rates, write_fx_rates
from app.models import AccountResult, EndpointResult, ProbeError
from app.permissions import evaluate_permissions
from app.secrets import CredentialError, Credentials
from app.transport import SignedTransport
from probes.runner import endpoint_evidence

_SEND_OK_XML = (
    b"<FlexStatementResponse timestamp='29 December, 2026 08:00 AM EST'>"
    b"<Status>Success</Status>"
    b"<ReferenceCode>9876543210</ReferenceCode>"
    b"</FlexStatementResponse>"
)
_WAIT_1019_XML = (
    b"<FlexStatementResponse>"
    b"<Status>Fail</Status>"
    b"<ErrorCode>1019</ErrorCode>"
    b"<ErrorMessage>Statement generation in progress</ErrorMessage>"
    b"</FlexStatementResponse>"
)
_STATEMENT_XML = (
    b"<FlexQueryResponse queryName='Snapshot' type='AF'>"
    b"<FlexStatements count='1'>"
    b"<FlexStatement accountId='U9999999' toDate='20261229'>"
    b"<AccountInformation accountId='U9999999' currency='USD' name='PRIVATE NAME'/>"
    b"<EquitySummaryInBase>"
    b"<EquitySummaryByReportDateInBase reportDate='20261229' currency='USD' "
    b"total='25000.50' cash='5000.50' stock='20000.00' options='0' bonds='0'/>"
    b"</EquitySummaryInBase>"
    b"<CashReport>"
    b"<CashReportCurrency currency='BASE_SUMMARY' endingCash='5000.50'/>"
    b"<CashReportCurrency currency='USD' endingCash='3000.50'/>"
    b"<CashReportCurrency currency='JPY' endingCash='300000'/>"
    b"</CashReport>"
    b"<OpenPositions>"
    b"<OpenPosition symbol='GOOGL' currency='USD' assetCategory='STK' "
    b"position='100' markPrice='200.00' positionValue='20000.00' "
    b"fifoPnlUnrealized='1200.00' fxRateToBase='1' levelOfDetail='SUMMARY'/>"
    b"<OpenPosition symbol='GOOGL' currency='USD' assetCategory='STK' "
    b"position='100' markPrice='200.00' positionValue='20000.00' levelOfDetail='LOT'/>"
    b"</OpenPositions>"
    b"<ConversionRates>"
    b"<ConversionRate fromCurrency='USD' toCurrency='JPY' rate='150.25'/>"
    b"</ConversionRates>"
    b"</FlexStatement>"
    b"</FlexStatements>"
    b"</FlexQueryResponse>"
)


def _ibkr_account() -> Account:
    return Account(
        id="ibkr",
        exchange="ibkr",
        label="IBKR",
        mode="flex",
        key_ref="keychain:exchange-dashboard/ibkr",
    )


def test_ibkr_credentials_and_permissions_validation():
    Credentials("tok-abc123", "123456").validate("ibkr")
    with pytest.raises(CredentialError, match="invalid_ibkr_query_id"):
        Credentials("tok-abc123", "not-digits").validate("ibkr")

    assert evaluate_permissions("ibkr", {"status": "Success", "has_reference_code": True}).allowed
    assert not evaluate_permissions("ibkr", {"status": "Fail", "has_reference_code": False}).allowed
    assert not evaluate_permissions("ibkr", {}).allowed


def test_ibkr_flex_two_step_poll_strips_pii_and_rejects_xxe():
    acc = _ibkr_account()
    creds = Credentials("flex-token", "123456")
    eps = {e.name: e for e in for_account(acc)}
    calls = []

    def handler(request: httpx.Request):
        calls.append(request.url.path)
        if request.url.path.endswith("/SendRequest"):
            return httpx.Response(200, content=_SEND_OK_XML)
        if len(calls) == 2:
            return httpx.Response(200, content=_WAIT_1019_XML)
        return httpx.Response(200, content=_STATEMENT_XML)

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        tr = SignedTransport(acc, creds, client, sleeper=lambda _: None)
        perm_payload = tr.get(eps["permissions"])
        assert perm_payload == {"status": "Success", "has_reference_code": True}
        tr.permissions_verified = True
        stmt_payload = tr.get(eps["flex_statement"])

    assert calls == [
        "/AccountManagement/FlexWebService/SendRequest",
        "/AccountManagement/FlexWebService/GetStatement",
        "/AccountManagement/FlexWebService/GetStatement",
    ]
    assert "U9999999" not in json.dumps(stmt_payload)
    assert "PRIVATE NAME" not in json.dumps(stmt_payload)
    ev = endpoint_evidence(eps["flex_statement"], stmt_payload)
    assert ev.numeric_evidence["ibkr.nav.USD"] == "25000.5"
    assert ev.numeric_evidence["ibkr.fx.USDJPY"] == "150.25"
    assert ev.numeric_evidence["ibkr.reportDate"] == "20261229"
    # LOT duplicate is skipped when SUMMARY exists
    googl_pos = [h for h in ev.holdings if h["asset"] == "GOOGL" and h["field"] == "position"]
    assert len(googl_pos) == 1
    assert googl_pos[0]["amount"] == "100"
    assert any(h["asset"] == "JPY" and h["amount"] == "300000" for h in ev.holdings)

    # XXE rejection
    xxe_xml = b'<!DOCTYPE foo [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><FlexStatementResponse/>'
    with httpx.Client(
        transport=httpx.MockTransport(lambda req: httpx.Response(200, content=xxe_xml))
    ) as client:
        tr2 = SignedTransport(acc, creds, client)
        with pytest.raises(ProbeError, match="unsafe_xml_response"):
            tr2.get(eps["permissions"])


def test_ibkr_and_crypto_render_separate_with_fx_conversion_payload():
    ibkr = _ibkr_account()
    binance = Account(
        id="binance",
        exchange="binance",
        label="币安",
        mode="unified",
        key_ref="keychain:exchange-dashboard/binance",
    )
    stamp = datetime(2026, 12, 30, 6, 0, tzinfo=UTC)
    ibkr_row = asdict(
        AccountResult(
            "ibkr",
            "ibkr",
            "flex",
            "probed",
            permissions="read_only",
            endpoints=[
                EndpointResult(
                    "flex_statement",
                    "/AccountManagement/FlexWebService/GetStatement",
                    "responded",
                    numeric_evidence={
                        "ibkr.nav.USD": "25000.50",
                        "ibkr.stockValue.USD": "20000.00",
                        "ibkr.cashTotal.USD": "5000.50",
                        "ibkr.reportDate": "20261229",
                        "ibkr.fx.USDJPY": "150.25",
                    },
                    holdings=[
                        {
                            "asset": "GOOGL",
                            "field": "position",
                            "amount": "100",
                            "currency": "GOOGL",
                            "semantics": "ibkr_stk_position",
                            "scope": "ibkr_stk",
                            "source": "/AccountManagement/FlexWebService/GetStatement",
                            "source_record": "pos.0",
                        },
                        {
                            "asset": "GOOGL",
                            "field": "positionValue",
                            "amount": "20000",
                            "currency": "USD",
                            "semantics": "broker_market_value",
                            "scope": "ibkr_stk",
                            "source": "/AccountManagement/FlexWebService/GetStatement",
                            "source_record": "pos.0",
                        },
                        {
                            "asset": "JPY",
                            "field": "endingCash",
                            "amount": "300000",
                            "currency": "JPY",
                            "semantics": "broker_cash_balance",
                            "scope": "broker_cash",
                            "source": "/AccountManagement/FlexWebService/GetStatement",
                            "source_record": "cash.1",
                        },
                    ],
                )
            ],
        )
    )
    binance_row = asdict(
        AccountResult(
            "binance",
            "binance",
            "unified",
            "probed",
            permissions="read_only_queries",
            endpoints=[
                EndpointResult(
                    "wallet_overview",
                    "/sapi/v1/asset/wallet/balance",
                    "responded",
                    numeric_evidence={"wallet.spot.usdtBalance": "1000"},
                )
            ],
        )
    )
    html_no_fx = render_portfolio(
        (binance, ibkr),
        {"binance": (stamp, binance_row), "ibkr": (stamp, ibkr_row)},
        fx_rates=None,
        now=stamp,
    )
    assert '≈ 1,000.00<span class="currency">USDT</span>' in html_no_fx
    assert "IBKR 证券净值（EOD）" in html_no_fx
    assert "$25,000.50 USD" in html_no_fx
    assert "¥300,000 JPY" in html_no_fx
    assert 'data-ccy="usd" type="button" disabled' in html_no_fx

    fx = {
        "version": 1,
        "fx_date": "2026-12-29",
        "fetched_at": stamp.isoformat(),
        "rates": {"USDTUSD": "0.9998", "USDJPY": "150.25"},
        "sources": {"USDTUSD": "Kraken public spot", "USDJPY": "ECB via Frankfurter"},
    }
    html_fx = render_portfolio(
        (binance, ibkr),
        {"binance": (stamp, binance_row), "ibkr": (stamp, ibkr_row)},
        fx_rates=fx,
        now=stamp,
    )
    assert 'data-ccy="usd" type="button" disabled' not in html_fx
    assert 'data-ccy="usd" type="button"' in html_fx
    assert "0.9998" in html_fx


def test_manual_holding_expiry_circuit_breaker_and_overlay_roundtrip(tmp_path: Path):
    now = datetime(2026, 12, 30, 6, 0, tzinfo=UTC)
    active_item = ManualHolding(
        asset="rGOOGL",
        amount=Decimal("10"),
        label="双币赢在途",
        settles_at=(now + timedelta(days=3)).isoformat(),
        strike_price=Decimal("285"),
    )
    expired_item = ManualHolding(
        asset="rNVDA",
        amount=Decimal("5"),
        label="双币赢已到期",
        settles_at=(now - timedelta(hours=2)).isoformat(),
    )
    assert manual_holding_state(active_item, now)[0] == "active"
    assert manual_holding_state(expired_item, now)[0] == "expired"

    bg2 = Account(
        id="bitget-2",
        exchange="bitget",
        label="Bitget-2",
        mode="unified",
        key_ref="keychain:exchange-dashboard/bitget-2",
        manual_holdings=(active_item, expired_item),
    )
    bg_row = asdict(
        AccountResult(
            "bitget-2",
            "bitget",
            "unified",
            "probed",
            permissions="read_only",
            endpoints=[
                EndpointResult(
                    "uta_equity",
                    "/api/v3/account/assets",
                    "responded",
                    numeric_evidence={"accountEquity": "100", "usdtEquity": "100"},
                ),
                EndpointResult(
                    "spot_prices",
                    "/api/v2/spot/market/tickers",
                    "responded",
                    numeric_evidence={"RGOOGLUSDT.lastPrice": "250", "RNVDAUSDT.lastPrice": "140"},
                ),
            ],
        )
    )
    groups = holding_groups(bg2, bg_row, now=now)
    assert [g["asset"] for g in groups] == ["rGOOGL"]

    html = render_portfolio((bg2,), {"bitget-2": (now, bg_row)}, now=now)
    # Only active rGOOGL (10 * 250 = 2500) + uta_equity(100) = 2600; expired rNVDA excluded!
    assert "≈ 2,600.00" in html
    assert "手动补录已到期停计提醒" in html
    assert "rNVDA" in html

    # Save/load manual_holdings.yaml overlay with 0600 permissions + config merge
    cfg_src = (Path(__file__).resolve().parents[2] / "accounts.example.yaml").read_text()
    cfg_path = tmp_path / "accounts.yaml"
    cfg_path.write_text(cfg_src, encoding="utf-8")
    overlay_path = tmp_path / "manual_holdings.yaml"
    save_manual_holdings_file(overlay_path, {"bitget-2": (active_item,)}, {"bitget-2"})
    assert stat.S_IMODE(overlay_path.stat().st_mode) == 0o600
    loaded = load_manual_holdings_file(overlay_path, {"bitget-2"})
    assert loaded["bitget-2"][0].asset == "rGOOGL"
    assert loaded["bitget-2"][0].strike_price == Decimal("285")
    merged_cfg = load_config(cfg_path)
    bg2_merged = next(a for a in merged_cfg.accounts if a.id == "bitget-2")
    assert len(bg2_merged.manual_holdings) == 1
    assert bg2_merged.manual_holdings[0].source == "overlay"

    with pytest.raises(ConfigError):
        load_manual_holdings_file(overlay_path, {"other"})


def test_public_fx_rates_fetch_and_0600_persistence(tmp_path: Path):
    def handler(request: httpx.Request):
        if "frankfurter" in request.url.host:
            return httpx.Response(
                200,
                json={"date": "2026-12-29", "base": "USD", "rates": {"JPY": 150.25, "EUR": 0.92}},
            )
        return httpx.Response(
            200, json={"error": [], "result": {"USDTZUSD": {"c": ["0.9999", "100"]}}}
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        payload = fetch_public_fx_rates(client)
    assert payload is not None
    assert payload["rates"]["USDJPY"] == "150.25"
    assert payload["rates"]["USDTUSD"] == "0.9999"
    fx_path = write_fx_rates(tmp_path, payload)
    assert fx_path.name == FX_FILENAME
    assert stat.S_IMODE(fx_path.stat().st_mode) == 0o600
    reloaded = load_fx_rates(tmp_path)
    assert reloaded is not None
    assert reloaded["rates"]["USDJPY"] == "150.25"


def test_unpriced_manual_holding_warns_without_inventing_price():
    now = datetime(2026, 12, 30, 6, 0, tzinfo=UTC)
    unpriced = ManualHolding(
        asset="GOOGL",
        amount=Decimal("2"),
        label="双币赢理财",
    )
    priced = ManualHolding(
        asset="rGOOGL",
        amount=Decimal("1"),
        label="双币赢理财",
    )
    bg2 = Account(
        id="bitget-2",
        exchange="bitget",
        label="Bitget-2",
        mode="unified",
        key_ref="keychain:exchange-dashboard/bitget-2",
        manual_holdings=(unpriced, priced),
    )
    bg_row = asdict(
        AccountResult(
            "bitget-2",
            "bitget",
            "unified",
            "probed",
            permissions="read_only",
            endpoints=[
                EndpointResult(
                    "uta_equity",
                    "/api/v3/account/assets",
                    "responded",
                    numeric_evidence={"accountEquity": "100", "usdtEquity": "100"},
                ),
                EndpointResult(
                    "spot_prices",
                    "/api/v2/spot/market/tickers",
                    "responded",
                    numeric_evidence={"RGOOGLUSDT.lastPrice": "284.78"},
                ),
            ],
        )
    )
    latest = {"bitget-2": (now, bg_row)}
    pmap = manual_holding_pricing_map((bg2,), latest, now=now)
    assert pmap[("bitget-2", "GOOGL")] is None
    assert pmap[("bitget-2", "RGOOGL")] == Decimal("284.78")

    html = render_portfolio((bg2,), latest, now=now)
    # Only priced rGOOGL (284.78) + uta_equity (100) = 384.78; unpriced GOOGL not guessed!
    assert "≈ 384.78" in html
    assert 'data-asset="GOOGL"' in html
    assert "手动补录 GOOGL 未匹配本所现货价（仅列示数量，未计入总额）" in html


def test_manual_modal_script_supports_one_click_save_and_settles_at():
    now = datetime(2026, 12, 30, 6, 0, tzinfo=UTC)
    bg2 = Account(
        id="bitget-2",
        exchange="bitget",
        label="Bitget-2",
        mode="unified",
        key_ref="keychain:exchange-dashboard/bitget-2",
    )
    html = render_portfolio((bg2,), {}, now=now)
    assert "function readPendingFormEntry()" in html
    assert "function normalizeSettlesAt(raw)" in html
    assert r"/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(s))return s+':00+09:00'" in html
    assert r"/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$/.test(s))return s+'+09:00'" in html
    assert "暂存并继续录入一条" in html
    assert 'data-preset="rGOOG"' in html
