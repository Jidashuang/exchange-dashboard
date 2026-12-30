"""Synthetic values verify portfolio arithmetic and the distinction from key safety."""

from dataclasses import asdict
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

from app.config import load_config
from app.dashboard import anchor, holding_groups, render_portfolio
from app.models import AccountResult, EndpointResult


def accounts():
    return load_config(Path(__file__).resolve().parents[2] / "accounts.example.yaml").accounts


def row(account, endpoints, status="probed", permission="read_only"):
    return asdict(
        AccountResult(
            account.id,
            account.exchange,
            account.mode,
            status,
            permissions=permission,
            endpoints=endpoints,
        )
    )


def test_numeric_portfolio_uses_one_anchor_per_account_not_holdings_or_other_denomination():
    configured = {a.id: a for a in accounts()}
    bybit, uta = configured["bybit"], configured["bitget-2"]
    a = EndpointResult(
        "unified_wallet",
        "/wallet",
        "responded",
        numeric_evidence={"list.0.totalEquity": "100.1234"},
        holdings=[
            {
                "asset": "BTC",
                "amount": "1",
                "field": "walletBalance",
                "source": "/wallet",
                "scope": "wallet",
                "product_id": None,
            },
            {
                "asset": "BTC",
                "amount": "100",
                "field": "usdValue",
                "source": "/wallet",
                "scope": "wallet",
                "product_id": None,
            },
        ],
    )
    b = EndpointResult(
        "uta_equity",
        "/assets",
        "responded",
        numeric_evidence={"accountEquity": "200", "usdtEquity": "9999"},
    )
    stamp = datetime.now(UTC)
    latest = {bybit.id: (stamp, row(bybit, [a])), uta.id: (stamp, row(uta, [b]))}
    html = render_portfolio(accounts(), latest)
    assert '$300.12<span class="currency">USD' in html
    assert "来自 2 / 5" in html
    assert 'data-asset="BTC"' in html
    assert 'data-value="100"' in html
    assert "未读取部分不计为零" in html
    assert "尚非实时同步" in html
    assert "9999" in html  # retained in diagnostics, never used in headline
    assert "覆盖不完整" in html
    assert anchor(bybit, latest[bybit.id][1])[0] == Decimal("100.1234")
    assert len(holding_groups(bybit, latest[bybit.id][1])) == 1


def test_missing_failed_anchor_is_not_zero_and_stale_success_is_not_substituted():
    bybit = next(a for a in accounts() if a.id == "bybit")
    failed = EndpointResult(
        "unified_wallet", "/wallet", "failed", numeric_evidence={"list.0.totalEquity": "500"}
    )
    data = row(bybit, [failed], "partial")
    assert anchor(bybit, data) is None
    html = render_portfolio((bybit,), {bybit.id: (datetime.now(UTC), data)})
    assert 'id="portfolio-value">—' in html
    assert "暂无 USD 权益数据" in html


def test_query_only_connection_not_mislabeled_as_no_reading_permission():
    binance = next(a for a in accounts() if a.id == "binance")
    data = row(
        binance,
        [
            EndpointResult(
                "pm_equity", "/account", "responded", numeric_evidence={"actualEquity": "10"}
            )
        ],
        permission="read_only_queries",
    )
    data["blockers"] = ["earn_write_permissions_unverifiable"]
    html = render_portfolio((binance,), {binance.id: (datetime.now(UTC), data)})
    assert "已读取 · 仅 GET 查询" in html
    assert "已知权限合格" in html
    assert 'id="portfolio-value">$10.00' in html
    assert "未通过权限检查" not in html


def test_classic_categories_sum_as_usdt_reference_without_usd_peg_or_earn_double_count():
    classic = next(a for a in accounts() if a.id == "bitget-1")
    data = row(
        classic,
        [
            EndpointResult(
                "classic_overview",
                "/balance",
                "responded",
                numeric_evidence={
                    "accountType.spot.usdtBalance": "100",
                    "accountType.earn.usdtBalance": "25",
                },
            ),
            EndpointResult(
                "flexible_earn",
                "/earn",
                "responded",
                holdings=[
                    {"asset": "USDT", "field": "holdAmount", "amount": "25", "source": "/earn"}
                ],
            ),
        ],
    )
    html = render_portfolio((classic,), {classic.id: (datetime.now(UTC), data)})
    assert "100.00 USDT" in html
    assert "25.00 USDT" in html
    assert "≈ 125.00" in html
    assert "$125.00" not in html
    assert "150.00" not in html


def test_zero_redeemed_earn_is_not_a_current_holding_and_escape_is_kept():
    bybit = next(a for a in accounts() if a.id == "bybit")
    data = row(
        bybit,
        [
            EndpointResult(
                "flexible_earn",
                "/earn",
                "responded",
                holdings=[
                    {"asset": "BTC", "field": "amount", "amount": "0", "source": "/earn"},
                    {"asset": "ETH", "field": "amount", "amount": "2", "source": "/earn"},
                ],
            )
        ],
    )
    assert [g["asset"] for g in holding_groups(bybit, data)] == ["ETH"]
