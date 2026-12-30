"""Synthetic regressions: a partially priced Binance book is not an account balance."""

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from app.dashboard import account_card, price_holdings, render_holding


def holding(account, asset, scope, quantity, estimate=None):
    return {
        "account": account,
        "asset": asset,
        "endpoint": scope,
        "quantity": Decimal(quantity),
        "estimate": estimate,
        "valuation": None,
        "evidence": {"field": "totalAmount" if scope == "flexible_earn" else "free + locked"},
    }


def quote_row(exchange, evidence):
    return {
        "exchange": exchange,
        "endpoints": [{"name": "spot_prices", "status": "responded", "numeric_evidence": evidence}],
    }


def test_partial_spot_is_not_presented_as_binance_balance_and_earn_caption_survives(account):
    account = replace(account, id="binance", exchange="binance")
    groups = [
        holding(account, "USDT", "spot_balances", "0.02", Decimal("0.02")),
        holding(account, "LDWBETH", "spot_balances", "1"),
        holding(account, "WBETH", "flexible_earn", "1", Decimal("2000")),
    ]
    row = {
        "status": "partial",
        "blockers": [],
        "permissions": "read_only_queries",
        "endpoints": [
            {"name": "spot_balances", "status": "responded"},
            {"name": "flexible_earn", "status": "responded"},
        ],
    }
    html = account_card(account, (datetime.now(UTC), row), groups)
    assert '<div class="amount">待核对</div>' in html
    assert "现货已估值 1 / 2" in html
    assert "理财已估值 1 / 1" in html
    assert "2,000.00 USDT" in html
    assert "1 / 3" not in html


def test_binance_uses_its_own_quotes_even_if_bybit_is_newer(account):
    account = replace(account, exchange="binance")
    groups = [holding(account, "ETH", "flexible_earn", "2")]
    now = datetime.now(UTC)
    latest = {
        "binance": (now, quote_row("binance", {"ETHUSDT.lastPrice": "10"})),
        "bybit": (now + timedelta(seconds=1), quote_row("bybit", {"ETHUSDT.lastPrice": "20"})),
    }
    price_holdings(groups, latest)
    assert groups[0]["estimate"] == Decimal("20")
    assert "币安现货价" in render_holding(groups[0])


def test_verified_two_hop_quotes_price_wrappers_but_do_not_invent_ld_or_stablecoin_peg(account):
    account = replace(account, exchange="binance")
    groups = [
        holding(account, "WBETH", "flexible_earn", "1"),
        holding(account, "BNSOL", "flexible_earn", "2"),
        holding(account, "LDWBETH", "spot_balances", "1"),
        holding(account, "USDC", "flexible_earn", "1"),
    ]
    latest = {
        "binance": (
            datetime.now(UTC),
            quote_row(
                "binance",
                {
                    "WBETHETH.lastPrice": "1.1",
                    "ETHUSDT.lastPrice": "2000",
                    "BNSOLSOL.lastPrice": "1.05",
                    "SOLUSDT.lastPrice": "100",
                },
            ),
        )
    }
    price_holdings(groups, latest)
    assert [g["estimate"] for g in groups] == [Decimal("2200"), Decimal("210"), None, None]
    assert "WBETHETH" in render_holding(groups[0])
