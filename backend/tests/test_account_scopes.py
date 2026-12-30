"""Endpoint denial and indicative quote prices have explicit scope boundaries."""

from dataclasses import replace
from datetime import UTC, datetime
from decimal import Decimal

from app import catalog
from app.catalog import Endpoint
from app.dashboard import holding_groups, price_holdings, render_holding
from app.models import ProbeError
from probes.runner import ProbeRunner, endpoint_evidence
from test_readonly_query_policy import flags
from test_runner import FakeTransport, Store


def test_pm_host_denial_does_not_hide_spot_sapi(account, credentials, monkeypatch):
    selected = replace(account, exchange="binance")
    permission = Endpoint(
        "permissions",
        "binance",
        ("unified",),
        "permissions",
        "api.binance.com",
        "/sapi/v1/account/apiRestrictions",
    )
    pm = replace(
        permission,
        name="pm_equity",
        kind="anchor",
        host="papi.binance.com",
        path="/papi/v1/account",
    )
    pm_balance = replace(pm, name="pm_balances", kind="balances", path="/papi/v1/balance")
    earn = replace(permission, name="flexible_earn", kind="earn", path="/sapi/v1/earn")
    monkeypatch.setattr(catalog, "ENDPOINTS", (permission, pm, pm_balance, earn))
    transport = FakeTransport(
        {
            "permissions": flags(),
            "pm_equity": ProbeError("authentication_failed"),
            "flexible_earn": {"rows": []},
        }
    )
    result = ProbeRunner(
        Store(credentials),
        lambda *args: transport,
        lambda seconds: None,
        allow_unverified_earn_readonly=True,
    ).run((selected,), live=True)
    assert transport.calls == ["permissions", "pm_equity", "flexible_earn"]
    assert result.accounts[0].endpoints[2].status == "skipped"
    assert result.accounts[0].endpoints[3].status == "responded"


def test_public_prices_persist_only_valid_usdt_quote_values():
    endpoint = Endpoint(
        "spot_prices", "bybit", ("unified",), "prices", "api.bybit.com", "/v5/market/tickers"
    )
    result = endpoint_evidence(
        endpoint,
        {
            "category": "spot",
            "list": [
                {"symbol": "BTCUSDT", "lastPrice": "10.125", "private": "do-not-retain"},
                {"symbol": "ETHUSDC", "lastPrice": "20"},
                {"symbol": "<script>USDT", "lastPrice": "10"},
                {"symbol": "BADUSDT", "lastPrice": "NaN"},
            ],
        },
    )
    assert result.numeric_evidence == {"BTCUSDT.lastPrice": "10.125"}
    assert "do-not-retain" not in repr(result)
    assert (
        endpoint_evidence(endpoint, {"category": "linear", "list": []}).status == "schema_unknown"
    )


def test_standard_spot_free_plus_locked_and_quote_not_mislabeled_usd(account):
    selected = replace(account, exchange="binance")
    endpoint = Endpoint(
        "spot_balances", "binance", ("unified",), "balances", "api.binance.com", "/api/v3/account"
    )
    result = endpoint_evidence(
        endpoint, {"balances": [{"asset": "BTC", "free": "1.1", "locked": "0.2"}]}
    )
    assert result.status == "responded"
    row = {
        "endpoints": [{"name": result.name, "status": result.status, "holdings": result.holdings}]
    }
    groups = holding_groups(selected, row)
    assert groups[0]["quantity"] == Decimal("1.3")
    latest = {
        "bybit": (
            datetime.now(UTC),
            {
                "endpoints": [
                    {
                        "name": "spot_prices",
                        "status": "responded",
                        "numeric_evidence": {"BTCUSDT.lastPrice": "10"},
                    }
                ]
            },
        )
    }
    price_holdings(groups, latest)
    html = render_holding(groups[0])
    assert "≈ 13.00 USDT" in html
    assert 'data-currency="USDT"' in html
    assert "$13.00" not in html
