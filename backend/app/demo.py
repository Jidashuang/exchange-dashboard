"""Offline 100% synthetic demo dataset and showcase dashboard generator.

Never reads Keychain, accounts.yaml, manual_holdings.yaml, or the network.
"""

import os
from dataclasses import asdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from app.config import Account, ManualHolding
from app.dashboard import render_portfolio
from app.models import AccountResult, EndpointResult
from app.timeseries import _window_payload

TOKYO = ZoneInfo("Asia/Tokyo")


def _synthetic_accounts(ref_now: datetime) -> tuple[Account, ...]:
    active_settle = (ref_now + timedelta(days=5)).isoformat()
    expired_settle = (ref_now - timedelta(hours=6)).isoformat()
    return (
        Account(
            id="binance",
            exchange="binance",
            label="币安",
            mode="unified",
            key_ref="keychain:exchange-dashboard/binance",
        ),
        Account(
            id="bitget-1",
            exchange="bitget",
            label="Bitget-1",
            mode="classic",
            key_ref="keychain:exchange-dashboard/bitget-1",
        ),
        Account(
            id="bitget-2",
            exchange="bitget",
            label="Bitget-2",
            mode="unified",
            key_ref="keychain:exchange-dashboard/bitget-2",
            manual_holdings=(
                ManualHolding(
                    asset="rGOOGL",
                    amount=Decimal("10"),
                    label="双币赢理财（合成演示）",
                    settles_at=active_settle,
                    strike_price=Decimal("300.00"),
                    source="overlay",
                ),
                ManualHolding(
                    asset="rNVDA",
                    amount=Decimal("4"),
                    label="双币赢已到期（合成演示）",
                    settles_at=expired_settle,
                    strike_price=Decimal("150.00"),
                    source="overlay",
                ),
            ),
        ),
        Account(
            id="bybit",
            exchange="bybit",
            label="Bybit",
            mode="unified",
            key_ref="keychain:exchange-dashboard/bybit",
        ),
        Account(
            id="gate",
            exchange="gate",
            label="Gate",
            mode="unified",
            key_ref="keychain:exchange-dashboard/gate",
        ),
        Account(
            id="ibkr",
            exchange="ibkr",
            label="IBKR",
            mode="flex",
            key_ref="keychain:exchange-dashboard/ibkr",
        ),
    )


def _holding(
    asset: str,
    field: str,
    amount: str,
    scope: str,
    source: str,
    record: str,
    *,
    currency: str | None = None,
    semantics: str = "demo_synthetic",
) -> dict[str, str | None]:
    return {
        "asset": asset,
        "field": field,
        "amount": amount,
        "currency": currency or asset,
        "semantics": semantics,
        "source": source,
        "scope": scope,
        "product_id": None,
        "source_record": record,
    }


def _position(
    symbol: str,
    side: str,
    size: str,
    entry: str,
    mark: str,
    liq: str,
    pnl: str,
    notional: str,
    margin: str,
    leverage: str,
    margin_mode: str,
    category: str,
    source: str,
    *,
    currency: str = "USDT",
) -> dict[str, str | None]:
    return {
        "symbol": symbol,
        "side": side,
        "size": size,
        "entry_price": entry,
        "mark_price": mark,
        "liq_price": liq,
        "unrealized_pnl": pnl,
        "pnl_currency": currency,
        "notional": notional,
        "margin": margin,
        "leverage": leverage,
        "margin_mode": margin_mode,
        "category": category,
        "source": source,
    }


def _synthetic_latest(ref_now: datetime) -> dict[str, tuple[datetime, dict]]:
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
                    numeric_evidence={
                        "wallet.um_futures.usdtBalance": "15200.00",
                        "wallet.earn.usdtBalance": "7450.00",
                        "wallet.funding.usdtBalance": "4200.00",
                        "wallet.spot.usdtBalance": "1600.00",
                    },
                ),
                EndpointResult(
                    "spot_balances",
                    "/api/v3/account",
                    "responded",
                    holdings=[
                        _holding("USDT", "free", "1600", "spot_wallet", "/api/v3/account", "b.0"),
                        _holding(
                            "LDUSDT",
                            "free",
                            "4200",
                            "spot_wallet",
                            "/api/v3/account",
                            "b.1",
                        ),
                    ],
                ),
                EndpointResult(
                    "flexible_earn",
                    "/sapi/v1/simple-earn/flexible/position",
                    "responded",
                    holdings=[
                        _holding(
                            "USDT",
                            "totalAmount",
                            "4200",
                            "earn",
                            "/sapi/v1/simple-earn/flexible/position",
                            "e.0",
                        ),
                        _holding(
                            "WBETH",
                            "totalAmount",
                            "1.0",
                            "earn",
                            "/sapi/v1/simple-earn/flexible/position",
                            "e.1",
                        ),
                    ],
                ),
                EndpointResult(
                    "funding_assets",
                    "/sapi/v1/asset/get-funding-asset",
                    "responded",
                    holdings=[
                        _holding(
                            "EQ_AAPL",
                            "free",
                            "10",
                            "funding_wallet",
                            "/sapi/v1/asset/get-funding-asset",
                            "f.0",
                        ),
                        _holding(
                            "BTC",
                            "free",
                            "0.02",
                            "funding_wallet",
                            "/sapi/v1/asset/get-funding-asset",
                            "f.1",
                        ),
                    ],
                ),
                EndpointResult(
                    "fapi_um_positions",
                    "/fapi/v2/positionRisk",
                    "responded",
                    positions=[
                        _position(
                            "BTCUSDT",
                            "long",
                            "0.25",
                            "91200",
                            "94000",
                            "62000",
                            "700.00",
                            "23500.00",
                            "2350.00",
                            "10",
                            "cross",
                            "USD-M",
                            "/fapi/v2/positionRisk",
                        ),
                        _position(
                            "BTCUSDT",
                            "short",
                            "0.15",
                            "92800",
                            "94000",
                            "128000",
                            "-180.00",
                            "14100.00",
                            "1410.00",
                            "10",
                            "cross",
                            "USD-M",
                            "/fapi/v2/positionRisk",
                        ),
                        _position(
                            "ETHUSDT",
                            "long",
                            "2.0",
                            "3050",
                            "3150",
                            "1820",
                            "200.00",
                            "6300.00",
                            "1260.00",
                            "5",
                            "cross",
                            "USD-M",
                            "/fapi/v2/positionRisk",
                        ),
                    ],
                ),
                EndpointResult(
                    "spot_prices",
                    "/api/v3/ticker/24hr",
                    "responded",
                    numeric_evidence={
                        "BTCUSDT.lastPrice": "94000",
                        "BTCUSDT.change24hPct": "2.45",
                        "ETHUSDT.lastPrice": "3150",
                        "ETHUSDT.change24hPct": "1.82",
                        "WBETHUSDT.lastPrice": "3250",
                        "WBETHUSDT.change24hPct": "1.90",
                        "SOLUSDT.lastPrice": "185",
                        "SOLUSDT.change24hPct": "-1.24",
                        "EQ_AAPLUSDT.lastPrice": "232",
                        "EQ_AAPLUSDT.change24hPct": "0.85",
                    },
                ),
            ],
        )
    )

    bitget1_row = asdict(
        AccountResult(
            "bitget-1",
            "bitget",
            "classic",
            "probed",
            permissions="read_only_queries",
            endpoints=[
                EndpointResult(
                    "classic_overview",
                    "/api/v2/account/all-account-balance",
                    "responded",
                    numeric_evidence={
                        "accountType.futures.usdtBalance": "5420.00",
                        "accountType.bots.usdtBalance": "2600.00",
                        "accountType.earn.usdtBalance": "1200.00",
                        "accountType.spot.usdtBalance": "600.00",
                    },
                ),
                EndpointResult(
                    "earn_account_assets",
                    "/api/v2/earn/account/assets",
                    "responded",
                    holdings=[
                        _holding(
                            "USDT",
                            "amount",
                            "1200",
                            "earn_overview",
                            "/api/v2/earn/account/assets",
                            "bg1.e.0",
                        )
                    ],
                ),
                EndpointResult(
                    "classic_spot_assets",
                    "/api/v2/spot/account/assets",
                    "responded",
                    holdings=[
                        _holding(
                            "BGB",
                            "available",
                            "120",
                            "classic_spot",
                            "/api/v2/spot/account/assets",
                            "bg1.s.0",
                        )
                    ],
                ),
                EndpointResult(
                    "classic_usdt-futures_positions",
                    "/api/v2/mix/position/all-position",
                    "responded",
                    positions=[
                        _position(
                            "SOLUSDT",
                            "long",
                            "35",
                            "178",
                            "185",
                            "142",
                            "245.00",
                            "6475.00",
                            "1295.00",
                            "5",
                            "cross",
                            "USDT-FUTURES",
                            "/api/v2/mix/position/all-position",
                        ),
                        _position(
                            "SUIUSDT",
                            "short",
                            "800",
                            "3.40",
                            "3.25",
                            "4.95",
                            "120.00",
                            "2600.00",
                            "866.67",
                            "3",
                            "isolated",
                            "USDT-FUTURES",
                            "/api/v2/mix/position/all-position",
                        ),
                    ],
                ),
                EndpointResult(
                    "spot_prices",
                    "/api/v2/spot/market/tickers",
                    "responded",
                    numeric_evidence={
                        "BGBUSDT.lastPrice": "5.00",
                        "BGBUSDT.change24hPct": "3.15",
                        "SOLUSDT.lastPrice": "185",
                        "SOLUSDT.change24hPct": "-1.24",
                        "SUIUSDT.lastPrice": "3.25",
                        "SUIUSDT.change24hPct": "-4.40",
                    },
                ),
            ],
        )
    )

    bitget2_row = asdict(
        AccountResult(
            "bitget-2",
            "bitget",
            "unified",
            "probed",
            permissions="read_only_queries",
            endpoints=[
                EndpointResult(
                    "uta_equity",
                    "/api/v3/account/assets",
                    "responded",
                    numeric_evidence={
                        "accountEquity": "1150.00",
                        "usdtEquity": "1150.00",
                    },
                    holdings=[
                        _holding(
                            "SOL",
                            "equity",
                            "4.0",
                            "uta_assets",
                            "/api/v3/account/assets",
                            "bg2.u.0",
                        ),
                        _holding(
                            "USDT",
                            "equity",
                            "410",
                            "uta_assets",
                            "/api/v3/account/assets",
                            "bg2.u.1",
                        ),
                    ],
                ),
                EndpointResult(
                    "uta_earn_savings_flexible",
                    "/api/v3/earn/savings/assets",
                    "responded",
                    holdings=[
                        _holding(
                            "ETH",
                            "holdAmount",
                            "1.0",
                            "earn",
                            "/api/v3/earn/savings/assets",
                            "bg2.e.0",
                        )
                    ],
                ),
                EndpointResult(
                    "uta_funding_assets",
                    "/api/v3/account/funding-assets",
                    "responded",
                    holdings=[
                        _holding(
                            "USDT",
                            "balance",
                            "500",
                            "funding_wallet",
                            "/api/v3/account/funding-assets",
                            "bg2.f.0",
                        )
                    ],
                ),
                EndpointResult(
                    "spot_prices",
                    "/api/v2/spot/market/tickers",
                    "responded",
                    numeric_evidence={
                        "RGOOGLUSDT.lastPrice": "285.00",
                        "RGOOGLUSDT.change24hPct": "1.62",
                        "RNVDAUSDT.lastPrice": "142.00",
                        "RNVDAUSDT.change24hPct": "-0.95",
                        "ETHUSDT.lastPrice": "3150.00",
                        "ETHUSDT.change24hPct": "1.82",
                        "SOLUSDT.lastPrice": "185.00",
                        "SOLUSDT.change24hPct": "-1.24",
                        "BGBUSDT.lastPrice": "5.00",
                        "BGBUSDT.change24hPct": "3.15",
                    },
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
                    numeric_evidence={"list.0.totalEquity": "125.00"},
                ),
                EndpointResult(
                    "flexible_earn",
                    "/v5/earn/position",
                    "responded",
                    holdings=[
                        _holding(
                            "USDT",
                            "amount",
                            "5200",
                            "earn",
                            "/v5/earn/position",
                            "by.e.0",
                        )
                    ],
                ),
                EndpointResult(
                    "funding_wallet",
                    "/v5/asset/transfer/query-account-coins-balance",
                    "responded",
                    holdings=[
                        _holding(
                            "USDT",
                            "walletBalance",
                            "1640",
                            "funding_wallet",
                            "/v5/asset/transfer/query-account-coins-balance",
                            "by.f.0",
                        )
                    ],
                ),
                EndpointResult(
                    "spot_prices",
                    "/v5/market/tickers",
                    "responded",
                    numeric_evidence={
                        "BTCUSDT.lastPrice": "94000",
                        "ETHUSDT.lastPrice": "3150",
                    },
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
                    "wallet_total",
                    "/api/v4/wallet/total_balance",
                    "responded",
                    numeric_evidence={
                        "walletTotal.usdtBalance": "5660.00",
                        "details.finance.usdtBalance": "4160.00",
                        "details.futures.usdtBalance": "1200.00",
                        "details.spot.usdtBalance": "300.00",
                    },
                ),
                EndpointResult(
                    "onchain_earn",
                    "/api/v4/earn/uni/lends",
                    "responded",
                    holdings=[
                        _holding(
                            "USDT",
                            "current_amount",
                            "4160",
                            "earn",
                            "/api/v4/earn/uni/lends",
                            "gt.e.0",
                        )
                    ],
                ),
                EndpointResult(
                    "unified_equity",
                    "/api/v4/unified/accounts",
                    "responded",
                    holdings=[
                        _holding(
                            "USDT",
                            "available",
                            "300",
                            "unified_wallet",
                            "/api/v4/unified/accounts",
                            "gt.u.0",
                        )
                    ],
                ),
                EndpointResult(
                    "usdt_futures_positions",
                    "/api/v4/futures/usdt/positions",
                    "responded",
                    positions=[
                        _position(
                            "ETH_USDT",
                            "long",
                            "0.5",
                            "3090",
                            "3150",
                            "2480",
                            "30.00",
                            "1575.00",
                            "315.00",
                            "5",
                            "isolated",
                            "USDT-FUTURES",
                            "/api/v4/futures/usdt/positions",
                        )
                    ],
                ),
                EndpointResult(
                    "spot_prices",
                    "/api/v4/spot/tickers",
                    "responded",
                    numeric_evidence={
                        "ETHUSDT.lastPrice": "3150",
                        "ETHUSDT.change24hPct": "1.82",
                    },
                ),
            ],
        )
    )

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
                        "ibkr.nav.USD": "24500.00",
                        "ibkr.stockValue.USD": "19200.00",
                        "ibkr.cashTotal.USD": "5300.00",
                        "ibkr.reportDate": (ref_now - timedelta(days=1)).strftime("%Y%m%d"),
                        "ibkr.fx.USDJPY": "154.20",
                    },
                    holdings=[
                        _holding(
                            "GOOGL",
                            "position",
                            "40",
                            "ibkr_stk",
                            "/AccountManagement/FlexWebService/GetStatement",
                            "pos.0",
                            semantics="ibkr_stk_position",
                        ),
                        _holding(
                            "GOOGL",
                            "positionValue",
                            "11400.00",
                            "ibkr_stk",
                            "/AccountManagement/FlexWebService/GetStatement",
                            "pos.0",
                            currency="USD",
                            semantics="broker_market_value",
                        ),
                        _holding(
                            "GOOGL",
                            "markPrice",
                            "285.00",
                            "ibkr_stk",
                            "/AccountManagement/FlexWebService/GetStatement",
                            "pos.0",
                            currency="USD",
                            semantics="broker_mark_price",
                        ),
                        _holding(
                            "MSFT",
                            "position",
                            "18",
                            "ibkr_stk",
                            "/AccountManagement/FlexWebService/GetStatement",
                            "pos.1",
                            semantics="ibkr_stk_position",
                        ),
                        _holding(
                            "MSFT",
                            "positionValue",
                            "7800.00",
                            "ibkr_stk",
                            "/AccountManagement/FlexWebService/GetStatement",
                            "pos.1",
                            currency="USD",
                            semantics="broker_market_value",
                        ),
                        _holding(
                            "MSFT",
                            "markPrice",
                            "433.33",
                            "ibkr_stk",
                            "/AccountManagement/FlexWebService/GetStatement",
                            "pos.1",
                            currency="USD",
                            semantics="broker_mark_price",
                        ),
                        _holding(
                            "USD",
                            "endingCash",
                            "3300.00",
                            "broker_cash",
                            "/AccountManagement/FlexWebService/GetStatement",
                            "cash.0",
                            currency="USD",
                            semantics="broker_cash_balance",
                        ),
                        _holding(
                            "JPY",
                            "endingCash",
                            "308400",
                            "broker_cash",
                            "/AccountManagement/FlexWebService/GetStatement",
                            "cash.1",
                            currency="JPY",
                            semantics="broker_cash_balance",
                        ),
                    ],
                )
            ],
        )
    )

    return {
        "binance": (ref_now, binance_row),
        "bitget-1": (ref_now, bitget1_row),
        "bitget-2": (ref_now, bitget2_row),
        "bybit": (ref_now, bybit_row),
        "gate": (ref_now, gate_row),
        "ibkr": (ref_now, ibkr_row),
    }


def _synthetic_history(ref_now: datetime) -> dict:
    values = [
        ("53100.00", 5),
        ("53680.00", 5),
        ("54020.00", 5),
        ("53890.00", 5),
        ("48200.00", 4),  # Intentional partial-coverage point to showcase dashed curve segment
        ("54560.00", 5),
        ("55140.00", 5),
        ("54980.00", 5),
        ("55720.00", 5),
        ("56310.00", 5),
        ("56890.00", 5),
        ("57150.00", 5),
        ("57840.00", 5),
        ("58420.00", 5),
    ]
    points = []
    for idx, (val, cov) in enumerate(values):
        offset_hours = (len(values) - 1 - idx) * 12
        dt = ref_now - timedelta(hours=offset_hours)
        points.append(
            {
                "ts": int(dt.timestamp()),
                "t": dt.astimezone(TOKYO).strftime("%m-%d %H:%M"),
                "v": val,
                "usd": "125.00",
                "cov": cov,
                "total": 5,
                "partial": cov < 5,
            }
        )
    last_ts = points[-1]["ts"]
    return {
        "total_runs": len(points),
        "24h": _window_payload(points, last_ts - 86400, 0),
        "7d": _window_payload(points, last_ts - 7 * 86400, 3600),
        "30d": _window_payload(points, last_ts - 30 * 86400, 6 * 3600),
        "all": _window_payload(points, 0, 86400),
    }


def _synthetic_fx(ref_now: datetime) -> dict:
    return {
        "version": 1,
        "fx_date": (ref_now - timedelta(days=1)).strftime("%Y-%m-%d"),
        "fetched_at": ref_now.isoformat(),
        "rates": {"USDTUSD": "0.9994", "USDJPY": "154.20"},
        "sources": {
            "USDTUSD": "Kraken public spot (demo)",
            "USDJPY": "ECB via Frankfurter (demo)",
        },
    }


def render_demo_portfolio(now: datetime | None = None) -> str:
    """Render a showcase dashboard HTML using 100% fictional synthetic data."""
    ref_now = now or datetime.now(UTC)
    accounts = _synthetic_accounts(ref_now)
    latest = _synthetic_latest(ref_now)
    return render_portfolio(
        accounts,
        latest,
        unreadable=0,
        history=_synthetic_history(ref_now),
        dust_threshold=Decimal("1"),
        fx_rates=_synthetic_fx(ref_now),
        now=ref_now,
    )


def write_demo_dashboard(output_path: Path, *, now: datetime | None = None) -> Path:
    """Atomically write the synthetic demo HTML without touching private files or Keychain."""
    if output_path.is_symlink() or output_path.parent.is_symlink():
        raise ValueError("Demo output path must not be a symbolic link")
    output_path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    html = render_demo_portfolio(now=now)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=output_path.parent, prefix=".demo_", delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)
        try:
            os.chmod(tmp_path, 0o644)
            tmp.write(html)
            tmp.close()
            os.replace(tmp_path, output_path)
        finally:
            tmp_path.unlink(missing_ok=True)
    return output_path
