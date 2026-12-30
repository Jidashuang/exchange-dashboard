"""Synthetic regression tests for multi-wallet summaries and active futures positions."""

from dataclasses import asdict, replace
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from app.catalog import Endpoint, for_account
from app.config import load_config
from app.dashboard import holding_groups, position_items, render_portfolio
from app.holdings import normalize_holdings, normalize_positions, normalized_anchor_evidence
from app.models import AccountResult, EndpointResult
from probes.runner import endpoint_evidence


def configured_accounts():
    return load_config(Path(__file__).resolve().parents[2] / "accounts.example.yaml").accounts


def test_binance_wallet_overview_and_fapi_v2_positions_extract_cleanly():
    accounts = {a.id: a for a in configured_accounts()}
    binance = accounts["binance"]
    overview_ep = next(e for e in for_account(binance) if e.name == "wallet_overview")
    evidence = normalized_anchor_evidence(
        overview_ep,
        [
            {"activate": True, "walletName": "Spot", "balance": "10.50"},
            {"activate": True, "walletName": "Funding", "balance": "200.25"},
            {"activate": True, "walletName": "USDⓈ-M Futures", "balance": "1000.00"},
            {"activate": True, "walletName": "Earn", "balance": "500.00"},
            {"activate": False, "walletName": "Options", "balance": "0"},
            {"activate": True, "walletName": "<script>", "balance": "9999"},
        ],
    )
    assert evidence == {
        "wallet.spot.usdtBalance": "10.5",
        "wallet.funding.usdtBalance": "200.25",
        "wallet.um_futures.usdtBalance": "1000",
        "wallet.earn.usdtBalance": "500",
    }

    pos_ep = next(e for e in for_account(binance) if e.name == "fapi_um_positions")
    positions = normalize_positions(
        pos_ep,
        [
            {
                "symbol": "BTCUSDT",
                "positionSide": "LONG",
                "positionAmt": "1.500",
                "entryPrice": "50000.0",
                "markPrice": "45000.0",
                "liquidationPrice": "35000.0",
                "unRealizedProfit": "-7500.0",
                "notional": "67500.0",
                "isolatedWallet": "0.00000000",
                "positionInitialMargin": "3375.0",
                "leverage": "20",
                "marginType": "cross",
            },
            {
                "symbol": "ETHUSDT",
                "positionSide": "BOTH",
                "positionAmt": "0.000",
                "entryPrice": "0.0",
            },
        ],
    )
    assert len(positions) == 1
    assert positions[0]["symbol"] == "BTCUSDT"
    assert positions[0]["side"] == "long"
    assert positions[0]["size"] == "1.5"
    assert positions[0]["margin"] == "3375"
    assert positions[0]["leverage"] == "20"
    assert positions[0]["margin_mode"] == "cross"
    assert positions[0]["unrealized_pnl"] == "-7500"


def test_bitget_bybit_and_gate_positions_and_spot_quotes_normalize():
    accounts = {a.id: a for a in configured_accounts()}
    bitget_classic = accounts["bitget-1"]
    bg_pos_ep = next(
        e for e in for_account(bitget_classic) if e.name == "classic_usdt-futures_positions"
    )
    bg_pos = normalize_positions(
        bg_pos_ep,
        {
            "data": [
                {
                    "symbol": "SOLUSDT",
                    "marginCoin": "USDT",
                    "marginSize": "55.5",
                    "holdSide": "short",
                    "marginMode": "crossed",
                    "total": "10",
                    "openPriceAvg": "60",
                    "markPrice": "55",
                    "liquidationPrice": "75",
                    "unrealizedPL": "50",
                    "leverage": "10",
                }
            ]
        },
    )
    assert len(bg_pos) == 1
    assert bg_pos[0]["side"] == "short"
    assert bg_pos[0]["margin"] == "55.5"
    assert bg_pos[0]["margin_mode"] == "cross"

    bg_price_ep = next(e for e in for_account(bitget_classic) if e.name == "spot_prices")
    bg_prices = endpoint_evidence(
        bg_price_ep, [{"symbol": "ETHUSDT", "lastPr": "1500.25"}, {"symbol": "BAD", "lastPr": "1"}]
    )
    assert bg_prices.numeric_evidence == {"ETHUSDT.lastPrice": "1500.25"}

    gate = accounts["gate"]
    gate_price_ep = next(e for e in for_account(gate) if e.name == "spot_prices")
    gate_prices = endpoint_evidence(
        gate_price_ep,
        [{"currency_pair": "GT_USDT", "last": "8.5"}, {"currency_pair": "BADPAIR", "last": "1"}],
    )
    assert gate_prices.numeric_evidence == {"GTUSDT.lastPrice": "8.5"}

    gate_pos_ep = next(e for e in for_account(gate) if e.name == "usdt_futures_positions")
    gate_pos = normalize_positions(
        gate_pos_ep,
        [
            {
                "contract": "BTC_USDT",
                "size": -4,
                "leverage": "0",
                "cross_leverage_limit": "15",
                "entry_price": "48000",
                "mark_price": "44000",
                "liq_price": "53000",
                "unrealised_pnl": "16",
                "value": "176",
                "initial_margin": "11.73",
            }
        ],
    )
    assert len(gate_pos) == 1
    assert gate_pos[0]["side"] == "short"
    assert gate_pos[0]["size"] == "4"
    assert gate_pos[0]["leverage"] == "15"
    assert gate_pos[0]["margin_mode"] == "cross"

    bybit = accounts["bybit"]
    bybit_pos_ep = next(e for e in for_account(bybit) if e.name == "linear_usdt_positions")
    bybit_pos = normalize_positions(
        bybit_pos_ep,
        {
            "result": {
                "list": [
                    {
                        "symbol": "BTCUSDT",
                        "side": "Buy",
                        "size": "0.25",
                        "avgPrice": "42000",
                        "markPrice": "43000",
                        "liqPrice": "35000",
                        "unrealisedPnl": "250",
                        "positionValue": "10750",
                        "positionIM": "1075",
                        "leverage": "10",
                        "tradeMode": 1,
                    }
                ]
            }
        },
    )
    assert len(bybit_pos) == 1
    assert bybit_pos[0]["side"] == "long"
    assert bybit_pos[0]["margin_mode"] == "isolated"


def test_portfolio_aggregates_disjoint_wallets_without_double_counting_or_usd_peg():
    accounts = configured_accounts()
    by_id = {a.id: a for a in accounts}
    stamp = datetime.now(UTC)

    binance_row = asdict(
        AccountResult(
            "binance",
            "binance",
            "unified",
            "partial",
            permissions="read_only_queries",
            endpoints=[
                EndpointResult(
                    "wallet_overview",
                    "/sapi/v1/asset/wallet/balance",
                    "responded",
                    numeric_evidence={
                        "wallet.um_futures.usdtBalance": "1000",
                        "wallet.earn.usdtBalance": "500",
                        "wallet.funding.usdtBalance": "200",
                        "wallet.spot.usdtBalance": "10",
                    },
                ),
                EndpointResult(
                    "spot_balances",
                    "/api/v3/account",
                    "responded",
                    holdings=[
                        {
                            "asset": "USDT",
                            "field": "free",
                            "amount": "10",
                            "source": "/api/v3/account",
                            "source_record": "0",
                        },
                        {
                            "asset": "USDT",
                            "field": "locked",
                            "amount": "0",
                            "source": "/api/v3/account",
                            "source_record": "0",
                        },
                        {
                            "asset": "LDWBETH",
                            "field": "free",
                            "amount": "1",
                            "source": "/api/v3/account",
                            "source_record": "1",
                        },
                        {
                            "asset": "LDWBETH",
                            "field": "locked",
                            "amount": "0",
                            "source": "/api/v3/account",
                            "source_record": "1",
                        },
                    ],
                ),
                EndpointResult(
                    "flexible_earn",
                    "/sapi/v1/simple-earn/flexible/position",
                    "responded",
                    holdings=[
                        {
                            "asset": "USDT",
                            "field": "totalAmount",
                            "amount": "500",
                            "source": "/sapi/v1/simple-earn/flexible/position",
                            "source_record": "0",
                        }
                    ],
                ),
                EndpointResult(
                    "fapi_um_positions",
                    "/fapi/v2/positionRisk",
                    "responded",
                    positions=[
                        {
                            "symbol": "BTCUSDT",
                            "side": "long",
                            "size": "1",
                            "entry_price": "45000",
                            "mark_price": "44000",
                            "liq_price": "35000",
                            "unrealized_pnl": "-1000",
                            "pnl_currency": "USDT",
                            "notional": "44000",
                            "margin": "2200",
                            "leverage": "20",
                            "margin_mode": "cross",
                            "category": "USD-M",
                        }
                    ],
                ),
                EndpointResult(
                    "pm_equity",
                    "/papi/v1/account",
                    "failed",
                    reason="authentication_failed",
                ),
            ],
        )
    )
    bybit_row = asdict(
        AccountResult(
            "bybit",
            "bybit",
            "unified",
            "probed",
            permissions="read_only",
            endpoints=[
                EndpointResult(
                    "unified_wallet",
                    "/v5/account/wallet-balance",
                    "responded",
                    numeric_evidence={"list.0.totalEquity": "2.50"},
                ),
                EndpointResult(
                    "funding_wallet",
                    "/v5/asset/transfer/query-account-coins-balance",
                    "responded",
                    holdings=[
                        {
                            "asset": "USDT",
                            "field": "walletBalance",
                            "amount": "50",
                            "source": "/v5/asset/transfer/query-account-coins-balance",
                            "source_record": "0",
                        }
                    ],
                ),
                EndpointResult(
                    "flexible_earn",
                    "/v5/earn/position",
                    "responded",
                    holdings=[
                        {
                            "asset": "USDT",
                            "field": "amount",
                            "amount": "240",
                            "source": "/v5/earn/position",
                            "source_record": "0",
                        }
                    ],
                ),
            ],
        )
    )
    gate_row = asdict(
        AccountResult(
            "gate",
            "gate",
            "unified",
            "probed",
            permissions="read_only",
            endpoints=[
                EndpointResult(
                    "unified_equity",
                    "/api/v4/unified/accounts",
                    "responded",
                    numeric_evidence={"unified_account_total_equity": "11.00"},
                    holdings=[
                        {
                            "asset": "USDT",
                            "field": "available",
                            "amount": "1",
                            "source": "/api/v4/unified/accounts",
                            "source_record": "balances.0",
                        }
                    ],
                ),
                EndpointResult(
                    "wallet_total",
                    "/api/v4/wallet/total_balance",
                    "responded",
                    numeric_evidence={
                        "walletTotal.usdtBalance": "100",
                        "details.finance.usdtBalance": "99",
                        "details.spot.usdtBalance": "1",
                    },
                ),
                EndpointResult(
                    "spot_balances",
                    "/api/v4/spot/accounts",
                    "responded",
                    holdings=[
                        {
                            "asset": "USDT",
                            "field": "available",
                            "amount": "1",
                            "source": "/api/v4/spot/accounts",
                            "source_record": "0",
                        },
                        {
                            "asset": "USDT",
                            "field": "locked",
                            "amount": "0",
                            "source": "/api/v4/spot/accounts",
                            "source_record": "0",
                        },
                    ],
                ),
            ],
        )
    )

    # Gate spot_balances duplicate of unified_equity is dropped from holdings table.
    assert len(holding_groups(by_id["gate"], gate_row)) == 1
    assert len(position_items(by_id["binance"], binance_row)) == 1

    latest = {
        "binance": (stamp, binance_row),
        "bybit": (stamp, bybit_row),
        "gate": (stamp, gate_row),
    }
    html = render_portfolio(accounts, latest)
    # Binance 1710 + Bybit (50 + 240 = 290) + Gate 100 = 2,100.00 USDT.
    # Neither Binance spot/earn/notional nor Gate unified $11 nor Bybit $2.50 is double-added!
    assert '≈ 2,100.00<span class="currency">USDT</span>' in html
    assert "另有独立 USD 钱包权益 $2.50 USD" in html
    assert (
        "$13.50" not in html
    )  # Gate $11 USD is inside Gate 100 USDT, never added to independent USD!
    assert "已读取 · 标准账户 · 仅 GET 查询" in html
    assert 'data-symbol="BTCUSDT"' in html
    assert "做多 20x" in html
    assert "-1,000.00 USDT" in html
    assert 'data-ld="true"' in html
    assert "隐藏 LD 凭证 (1)" in html


def test_locked_earn_and_gate_lends_holdings_normalization():
    locked_ep = Endpoint(
        "locked_earn",
        "binance",
        ("unified",),
        "earn",
        "api.binance.com",
        "/sapi/v1/simple-earn/locked/position",
    )
    rows = normalize_holdings(
        locked_ep,
        {"rows": [{"asset": "SOL", "amount": "5.5", "rewardAmt": "0.1", "projectId": "SOL30D"}]},
    )
    assert {r["field"]: r["amount"] for r in rows} == {"amount": "5.5", "rewardAmt": "0.1"}

    gate_ep = Endpoint(
        "flexible_earn",
        "gate",
        ("unified",),
        "earn",
        "api.gateio.ws",
        "/api/v4/earn/uni/lends",
    )
    g_rows = normalize_holdings(
        gate_ep,
        [{"currency": "GT", "amount": "10.5", "lent_amount": "10.5", "frozen_amount": "0"}],
    )
    gate_acc = replace(configured_accounts()[0], id="gate", exchange="gate")
    groups = holding_groups(
        gate_acc,
        {"endpoints": [{"name": "flexible_earn", "status": "responded", "holdings": g_rows}]},
    )
    assert len(groups) == 1
    assert groups[0]["quantity"] == Decimal("10.5")


def test_bitget_uta_non_withdrawal_write_key_policy_and_funding_assets():
    from app.permissions import evaluate_permissions

    no_withdraw = {"permType": "read_and_write", "permissions": ["uta_mgt"]}
    assert not evaluate_permissions("bitget", no_withdraw, mode="unified").allowed
    allowed = evaluate_permissions(
        "bitget", no_withdraw, mode="unified", allow_write_key_readonly=True
    )
    assert allowed.allowed
    assert allowed.status == "read_only_queries"
    assert allowed.reason == "write_capable_key_get_only"

    with_withdraw = {"permType": "read_and_write", "permissions": ["uta_mgt", "withdraw"]}
    denied = evaluate_permissions(
        "bitget", with_withdraw, mode="unified", allow_write_key_readonly=True
    )
    assert not denied.allowed
    assert denied.status == "unsafe"
    assert denied.reason == "key_allows_withdrawals"

    fund_ep = Endpoint(
        "uta_funding_assets",
        "bitget",
        ("unified",),
        "balances",
        "api.bitget.com",
        "/api/v3/account/funding-assets",
    )
    rows = normalize_holdings(
        fund_ep,
        {"data": [{"coin": "USDT", "balance": "15.5", "available": "15", "frozen": "0.5"}]},
    )
    assert {r["field"]: r["amount"] for r in rows} == {
        "balance": "15.5",
        "available": "15",
        "frozen": "0.5",
    }


def test_bitget_uta_v3_earn_rgoogl_case_insensitive_pricing_and_manual_dual_investment():
    from app.config import ManualHolding

    accounts = configured_accounts()
    by_id = {a.id: a for a in accounts}
    bitget_uta = replace(
        by_id["bitget-2"],
        manual_holdings=(ManualHolding("rGOOGL", Decimal("10"), "双币赢理财"),),
    )
    all_accounts = tuple(bitget_uta if a.id == "bitget-2" else a for a in accounts)
    stamp = datetime.now(UTC)

    savings_ep = Endpoint(
        "uta_earn_savings_flexible",
        "bitget",
        ("unified",),
        "earn",
        "api.bitget.com",
        "/api/v3/earn/savings/assets",
    )
    savings_holdings = normalize_holdings(
        savings_ep,
        {"data": {"resultList": [{"productId": "p1", "productCoin": "USDT", "holdAmount": "200"}]}},
    )
    assert len(savings_holdings) == 1
    assert savings_holdings[0]["amount"] == "200"

    bitget_row = asdict(
        AccountResult(
            "bitget-2",
            "bitget",
            "unified",
            "partial",
            permissions="read_only_queries",
            endpoints=[
                EndpointResult(
                    "uta_equity",
                    "/api/v3/account/assets",
                    "responded",
                    numeric_evidence={"accountEquity": "40", "usdtEquity": "40"},
                ),
                EndpointResult(
                    "uta_funding_assets",
                    "/api/v3/account/funding-assets",
                    "responded",
                    holdings=[
                        {
                            "asset": "rGOOGL",
                            "field": "balance",
                            "amount": "0.01",
                            "source": "/api/v3/account/funding-assets",
                            "source_record": "funding.0",
                        }
                    ],
                ),
                EndpointResult(
                    "uta_earn_savings_flexible",
                    "/api/v3/earn/savings/assets",
                    "responded",
                    holdings=savings_holdings,
                ),
                EndpointResult(
                    "uta_earn_savings_account",
                    "/api/v3/earn/savings/account",
                    "responded",
                    numeric_evidence={"usdtAmount": "200"},
                ),
                EndpointResult(
                    "spot_prices",
                    "/api/v2/spot/market/tickers",
                    "responded",
                    numeric_evidence={"RGOOGLUSDT.lastPrice": "250"},
                ),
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
                    numeric_evidence={"wallet.spot.usdtBalance": "100"},
                )
            ],
        )
    )

    html = render_portfolio(
        all_accounts,
        {"binance": (stamp, binance_row), "bitget-2": (stamp, bitget_row)},
    )
    # bitget-2 = uta_equity(40) + savings(200) + funding rGOOGL(0.01 * 250 = 2.50)
    #            + manual Dual Investment rGOOGL(10 * 250 = 2,500) = 2,742.50 USDT.
    # Plus binance(100) = 2,842.50 USDT!
    assert '≈ 2,842.50<span class="currency">USDT</span>' in html
    assert "手动补录（双币赢等） 2,500.00" in html
    assert "RGOOGLUSDT" in html
    assert "配置手动补录（非 API 自动读取）" in html
    assert 'id="group-assets"' in html
    assert "同名币种加总" in html
    assert 'data-usdt="2500.0"' in html or 'data-usdt="2500"' in html


def test_binance_funding_us_stocks_normalize_and_price_via_btc_valuation():
    accounts = configured_accounts()
    by_id = {a.id: a for a in accounts}
    binance = by_id["binance"]
    fund_ep = next(e for e in for_account(binance) if e.name == "funding_assets")
    holdings = normalize_holdings(
        fund_ep,
        [
            {
                "asset": "EQ_NVDA",
                "free": "8.991148172",
                "locked": "0",
                "freeze": "0",
                "withdrawing": "0",
                "btcValuation": "0.025",
            }
        ],
    )
    assert any(h["asset"] == "EQ_NVDA" and h["field"] == "btcValuation" for h in holdings)

    stamp = datetime.now(UTC)
    binance_row = asdict(
        AccountResult(
            "binance",
            "binance",
            "unified",
            "partial",
            permissions="read_only_queries",
            endpoints=[
                EndpointResult(
                    "wallet_overview",
                    "/sapi/v1/asset/wallet/balance",
                    "responded",
                    numeric_evidence={"wallet.funding.usdtBalance": "1100"},
                ),
                EndpointResult(
                    "funding_assets",
                    "/sapi/v1/asset/get-funding-asset",
                    "responded",
                    holdings=holdings,
                ),
                EndpointResult(
                    "spot_prices",
                    "/api/v3/ticker/price",
                    "responded",
                    numeric_evidence={"BTCUSDT.lastPrice": "44000"},
                ),
            ],
        )
    )
    html = render_portfolio((binance,), {"binance": (stamp, binance_row)})
    assert 'data-asset="EQ_NVDA"' in html
    assert "1,100.00 USDT" in html
    assert "BTC估值 × BTCUSDT" in html
