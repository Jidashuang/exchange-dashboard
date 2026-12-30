"""Whitelisted numeric evidence, not additive holdings or a portfolio valuation.

Payloads are already unwrapped by the probe; documented exchange envelopes are
also accepted. No arbitrary response strings or raw records are retained.
"""

import re
from decimal import Decimal
from typing import Any

from app.catalog import Endpoint
from app.models import ProbeError, decimal_value

_IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}\Z", re.ASCII)
_CLASSIC_CATEGORIES = frozenset({"spot", "futures", "funding", "earn", "bots", "margin", "uta"})
_GATE_CATEGORIES = frozenset(
    {
        "spot",
        "margin",
        "futures",
        "delivery",
        "finance",
        "quant",
        "options",
        "payment",
        "unified",
        "cross_margin",
        "warrant",
        "cbbc",
    }
)
_BINANCE_WALLETS = {
    "Spot": "spot",
    "Funding": "funding",
    "Cross Margin": "cross_margin",
    "Isolated Margin": "isolated_margin",
    "USDⓈ-M Futures": "um_futures",
    "USDS-M Futures": "um_futures",
    "COIN-M Futures": "cm_futures",
    "Earn": "earn",
    "Options": "options",
    "Trading Bots": "trading_bots",
    "Copy Trading": "copy_trading",
    "Third Party": "third_party",
}


def _identifier(value: Any) -> str | None:
    return value if isinstance(value, str) and _IDENTIFIER.fullmatch(value) else None


def _amount(value: Any) -> str | None:
    if not isinstance(value, (str, int, Decimal)) or isinstance(value, bool):
        return None
    try:
        if len(str(value)) > 128:
            return None
        number = decimal_value(value)
    except (ProbeError, ValueError):
        return None
    if number and not -128 <= number.adjusted() <= 128:
        return None
    if not number:
        return "0"
    text = format(number, "f")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _positive_amount(value: Any) -> str | None:
    text = _amount(value)
    if text is None:
        return None
    return text if Decimal(text) > 0 else None


def _payload(endpoint: Endpoint, payload: Any) -> Any:
    if isinstance(payload, dict):
        if endpoint.exchange == "bybit" and "result" in payload:
            return payload["result"]
        if endpoint.exchange == "bitget" and "data" in payload:
            return payload["data"]
    return payload


def _records(payload: Any, key: str | None = None) -> list:
    if key is not None:
        payload = payload.get(key) if isinstance(payload, dict) else None
    return payload if isinstance(payload, list) else []


def _append_fields(
    output: list[dict[str, str | None]],
    endpoint: Endpoint,
    record: Any,
    asset_key: str,
    fields: tuple[tuple[str, str, str | None], ...],
    scope: str,
    source_record: str,
    product_key: str | None = None,
) -> None:
    if not isinstance(record, dict) or (asset := _identifier(record.get(asset_key))) is None:
        return
    product = _identifier(record.get(product_key)) if product_key else None
    for field, semantics, currency in fields:
        value = _amount(record.get(field))
        if value is not None:
            output.append(
                {
                    "asset": asset,
                    "field": field,
                    "amount": value,
                    "currency": currency or asset,
                    "semantics": semantics,
                    "source": endpoint.path,
                    "scope": scope,
                    "product_id": product,
                    "source_record": source_record,
                }
            )


def normalize_holdings(endpoint: Endpoint, payload: Any) -> list[dict[str, str | None]]:
    """Return separate, non-additive field evidence; missing/invalid is omitted.

    ``currency`` is the field's unit, not a guessed conversion. ``source_record``
    identifies the response row without retaining private order IDs. In particular,
    Bybit usdValue describes wallet valuation, not assumed net coin equity.
    """
    payload = _payload(endpoint, payload)
    output: list[dict[str, str | None]] = []
    route = endpoint.exchange, endpoint.path
    if route == ("bybit", "/v5/account/wallet-balance"):
        books = _records(payload, "list")
        coins = _records(books[0], "coin") if books else []
        fields = (
            ("equity", "coin_equity", None),
            ("walletBalance", "wallet_balance", None),
            ("usdValue", "wallet_usd_value_not_net_equity", "USD"),
            ("borrowAmount", "total_borrow_amount", None),
            ("spotBorrow", "spot_borrow_amount", None),
            ("accruedInterest", "accrued_interest", None),
        )
        for index, record in enumerate(coins):
            _append_fields(
                output, endpoint, record, "coin", fields, "unified_wallet", f"list.0.coin.{index}"
            )
    elif route == ("binance", "/api/v3/account"):
        fields = (("free", "spot_free_balance", None), ("locked", "spot_locked_balance", None))
        for index, record in enumerate(_records(payload, "balances")):
            _append_fields(
                output, endpoint, record, "asset", fields, "spot_wallet", f"balances.{index}"
            )
    elif route == ("binance", "/papi/v1/balance"):
        fields = (
            ("totalWalletBalance", "wallet_balance", None),
            ("negativeBalance", "negative_balance", None),
            ("umUnrealizedPNL", "um_unrealized_pnl", None),
            ("cmUnrealizedPNL", "cm_unrealized_pnl", None),
            ("crossMarginBorrowed", "cross_margin_borrowed", None),
            ("crossMarginInterest", "cross_margin_interest", None),
        )
        for index, record in enumerate(_records(payload)):
            _append_fields(output, endpoint, record, "asset", fields, "pm_balance", str(index))
    elif route == ("bitget", "/api/v2/spot/account/assets"):
        fields = (
            ("available", "available_balance", None),
            ("frozen", "frozen_balance", None),
            ("locked", "locked_balance", None),
        )
        for index, record in enumerate(_records(payload)):
            _append_fields(output, endpoint, record, "coin", fields, "classic_spot", str(index))
    elif route == ("bitget", "/api/v3/account/assets"):
        fields = (
            ("equity", "coin_equity", None),
            ("available", "available_balance", None),
            ("locked", "locked_balance", None),
            ("usdValue", "coin_equity_usd_value", "USD"),
            ("debt", "debt", None),
        )
        for index, record in enumerate(_records(payload, "assets")):
            _append_fields(
                output, endpoint, record, "coin", fields, "uta_assets", f"assets.{index}"
            )
    elif route == ("bitget", "/api/v3/account/funding-assets"):
        fields = (
            ("balance", "funding_total_balance", None),
            ("available", "funding_available_balance", None),
            ("frozen", "funding_frozen_balance", None),
        )
        for index, record in enumerate(_records(payload)):
            _append_fields(
                output, endpoint, record, "coin", fields, "funding_wallet", f"funding.{index}"
            )
    elif route == ("bybit", "/v5/earn/position"):
        fields = (
            ("amount", "total_staked_amount", None),
            ("availableAmount", "redeemable_amount", None),
            ("claimableYield", "claimable_yield", None),
        )
        for index, record in enumerate(_records(payload, "list")):
            _append_fields(
                output, endpoint, record, "coin", fields, "earn", f"list.{index}", "productId"
            )
    elif route == ("binance", "/sapi/v1/simple-earn/flexible/position"):
        fields = (
            ("totalAmount", "flexible_position_total_amount", None),
            ("collateralAmount", "collateral_amount_not_additive", None),
        )
        for index, record in enumerate(_records(payload, "rows")):
            _append_fields(
                output, endpoint, record, "asset", fields, "earn", f"rows.{index}", "productId"
            )
    elif route == ("binance", "/sapi/v1/simple-earn/locked/position"):
        fields = (
            ("amount", "locked_position_principal", None),
            ("rewardAmt", "accrued_reward_not_additive", None),
        )
        for index, record in enumerate(_records(payload, "rows")):
            product_key = (
                "projectId"
                if isinstance(record, dict) and record.get("projectId")
                else "positionId"
            )
            _append_fields(
                output,
                endpoint,
                record,
                "asset",
                fields,
                "locked_earn",
                f"rows.{index}",
                product_key,
            )
    elif route == ("binance", "/sapi/v1/asset/get-funding-asset"):
        fields = (
            ("free", "funding_free_balance", None),
            ("locked", "funding_locked_balance", None),
            ("freeze", "funding_frozen_balance", None),
            ("withdrawing", "funding_withdrawing_balance", None),
            ("btcValuation", "funding_btc_valuation", "BTC"),
        )
        for index, record in enumerate(_records(payload)):
            _append_fields(
                output, endpoint, record, "asset", fields, "funding_wallet", f"funding.{index}"
            )
    elif route in {("binance", "/fapi/v3/account"), ("binance", "/dapi/v1/account")}:
        scope = "um_futures" if "/fapi/" in endpoint.path else "cm_futures"
        fields = (
            ("marginBalance", "futures_margin_balance", None),
            ("walletBalance", "futures_wallet_balance", None),
            ("unrealizedProfit", "futures_unrealized_pnl", None),
        )
        for index, record in enumerate(_records(payload, "assets")):
            _append_fields(output, endpoint, record, "asset", fields, scope, f"assets.{index}")
    elif route == ("binance", "/sapi/v1/margin/account"):
        fields = (
            ("netAsset", "margin_net_asset", None),
            ("free", "margin_free_balance", None),
            ("locked", "margin_locked_balance", None),
            ("borrowed", "margin_borrowed_amount", None),
            ("interest", "margin_accrued_interest", None),
        )
        for index, record in enumerate(_records(payload, "userAssets")):
            _append_fields(
                output,
                endpoint,
                record,
                "asset",
                fields,
                "cross_margin",
                f"userAssets.{index}",
            )
    elif route == ("bybit", "/v5/asset/transfer/query-account-coins-balance"):
        fields = (
            ("walletBalance", "funding_wallet_balance", None),
            ("transferBalance", "transferable_balance", None),
        )
        for index, record in enumerate(_records(payload, "balance")):
            _append_fields(
                output,
                endpoint,
                record,
                "coin",
                fields,
                "funding_wallet",
                f"balance.{index}",
            )
    elif route == ("gate", "/api/v4/spot/accounts"):
        fields = (
            ("available", "spot_available_balance", None),
            ("locked", "spot_locked_balance", None),
        )
        for index, record in enumerate(_records(payload)):
            _append_fields(output, endpoint, record, "currency", fields, "spot_wallet", str(index))
    elif route == ("gate", "/api/v4/unified/accounts") and isinstance(payload, dict):
        balances = payload.get("balances")
        if isinstance(balances, dict):
            fields = (
                ("available", "unified_available_balance", None),
                ("freeze", "unified_frozen_balance", None),
                ("borrowed", "unified_borrowed_balance", None),
            )
            for index, (coin, record) in enumerate(sorted(balances.items())):
                if isinstance(record, dict) and _identifier(coin) is not None:
                    enriched = {**record, "currency": coin}
                    _append_fields(
                        output,
                        endpoint,
                        enriched,
                        "currency",
                        fields,
                        "unified_wallet",
                        f"balances.{index}",
                    )
    elif route == ("gate", "/api/v4/earn/uni/lends"):
        fields = (
            ("current_amount", "current_lending_principal", None),
            ("amount", "initial_lending_amount", None),
            ("lent_amount", "matched_lent_amount", None),
            ("unlent_amount", "unmatched_lending_amount", None),
            ("frozen_amount", "frozen_lending_amount", None),
        )
        for index, record in enumerate(_records(payload)):
            _append_fields(output, endpoint, record, "currency", fields, "earn", f"lends.{index}")
    elif route in {
        ("bitget", "/api/v2/earn/savings/assets"),
        ("bitget", "/api/v3/earn/savings/assets"),
    }:
        fields = (("holdAmount", "current_subscription_amount", None),)
        for index, record in enumerate(_records(payload, "resultList")):
            _append_fields(
                output,
                endpoint,
                record,
                "productCoin",
                fields,
                "earn",
                f"resultList.{index}",
                "productId",
            )
    elif route == ("bitget", "/api/v3/earn/elite-assets"):
        fields = (("holdingAmount", "elite_holding_amount", None),)
        for index, record in enumerate(_records(payload, "resultList")):
            _append_fields(
                output,
                endpoint,
                record,
                "productCoin",
                fields,
                "onchain_earn",
                f"resultList.{index}",
                "productId",
            )
    elif route == ("bitget", "/api/v2/earn/account/assets"):
        fields = (("amount", "earn_account_holding_amount", None),)
        for index, record in enumerate(_records(payload)):
            _append_fields(
                output,
                endpoint,
                record,
                "coin",
                fields,
                "earn_overview",
                f"earn.{index}",
            )
    elif route == ("ibkr", "/AccountManagement/FlexWebService/GetStatement") and isinstance(
        payload, dict
    ):
        positions = payload.get("open_positions", [])
        if isinstance(positions, list):
            has_summary = any(
                isinstance(r, dict) and r.get("levelOfDetail") == "SUMMARY" for r in positions
            )
            for index, record in enumerate(positions):
                if not isinstance(record, dict):
                    continue
                if has_summary and record.get("levelOfDetail") not in (None, "SUMMARY"):
                    continue
                qty = _amount(record.get("position"))
                if qty is None or Decimal(qty) == 0:
                    continue
                ccy = _identifier(record.get("currency")) or "USD"
                cat = _identifier(record.get("assetCategory")) or "STK"
                scope = f"ibkr_{cat.lower()}"
                fields = (
                    ("position", f"ibkr_{cat.lower()}_position", None),
                    ("positionValue", "broker_market_value", ccy),
                    ("markPrice", "broker_mark_price", ccy),
                    ("fifoPnlUnrealized", "broker_unrealized_pnl", ccy),
                )
                _append_fields(output, endpoint, record, "symbol", fields, scope, f"pos.{index}")
        cash_rows = payload.get("cash_report", [])
        if isinstance(cash_rows, list):
            for index, record in enumerate(cash_rows):
                if not isinstance(record, dict):
                    continue
                ccy = _identifier(record.get("currency"))
                if ccy is None or ccy == "BASE_SUMMARY":
                    continue
                cash_val = _amount(record.get("endingCash"))
                if cash_val is None or Decimal(cash_val) == 0:
                    continue
                _append_fields(
                    output,
                    endpoint,
                    record,
                    "currency",
                    (("endingCash", "broker_cash_balance", ccy),),
                    "broker_cash",
                    f"cash.{index}",
                )
    return output


def _margin_mode(raw: Any) -> str | None:
    if not isinstance(raw, str):
        return None
    lowered = raw.strip().lower()
    if lowered in {"isolated", "fixed"}:
        return "isolated"
    if lowered in {"cross", "crossed"}:
        return "cross"
    return None


def _abs_amount(value: Any) -> str | None:
    text = _amount(value)
    if text is None:
        return None
    number = abs(Decimal(text))
    if number == 0:
        return None
    rendered = format(number, "f")
    return rendered.rstrip("0").rstrip(".") if "." in rendered else rendered


def normalize_positions(endpoint: Endpoint, payload: Any) -> list[dict[str, str | None]]:
    """Extract active open derivative positions only; zero-size rows are skipped."""
    payload = _payload(endpoint, payload)
    route = endpoint.exchange, endpoint.path
    params = dict(endpoint.params)
    output: list[dict[str, str | None]] = []

    if route in {
        ("binance", "/fapi/v2/positionRisk"),
        ("binance", "/fapi/v3/positionRisk"),
        ("binance", "/dapi/v1/positionRisk"),
        ("binance", "/papi/v1/um/positionRisk"),
        ("binance", "/papi/v1/cm/positionRisk"),
    }:
        is_cm = "/dapi/" in endpoint.path or "/cm/" in endpoint.path
        category = "COIN-M" if is_cm else "USD-M"
        for record in _records(payload):
            if not isinstance(record, dict):
                continue
            symbol = _identifier(record.get("symbol"))
            raw_amt = _amount(record.get("positionAmt"))
            if symbol is None or raw_amt is None or Decimal(raw_amt) == 0:
                continue
            amt = Decimal(raw_amt)
            pos_side = str(record.get("positionSide", "")).upper()
            side = (
                pos_side.lower()
                if pos_side in {"LONG", "SHORT"}
                else ("long" if amt > 0 else "short")
            )
            pnl_coin = _identifier(record.get("marginAsset"))
            if pnl_coin is None:
                if is_cm:
                    base = symbol.split("USD", 1)[0]
                    pnl_coin = _identifier(base)
                else:
                    pnl_coin = "USDC" if symbol.endswith("USDC") else "USDT"
            output.append(
                {
                    "symbol": symbol,
                    "side": side,
                    "size": _abs_amount(raw_amt),
                    "entry_price": _positive_amount(record.get("entryPrice")),
                    "mark_price": _positive_amount(record.get("markPrice")),
                    "liq_price": _positive_amount(record.get("liquidationPrice")),
                    "unrealized_pnl": _amount(record.get("unRealizedProfit")),
                    "pnl_currency": pnl_coin,
                    "notional": _abs_amount(record.get("notional") or record.get("notionalValue")),
                    "margin": (
                        _positive_amount(record.get("positionInitialMargin"))
                        or _positive_amount(record.get("initialMargin"))
                        or _positive_amount(record.get("isolatedMargin"))
                        or _positive_amount(record.get("isolatedWallet"))
                    ),
                    "leverage": _positive_amount(record.get("leverage")),
                    "margin_mode": _margin_mode(record.get("marginType")),
                    "category": category,
                    "source": endpoint.path,
                }
            )
    elif route in {
        ("bitget", "/api/v2/mix/position/all-position"),
        ("bitget", "/api/v3/position/current-position"),
    }:
        records = (
            _records(payload, "list")
            if isinstance(payload, dict) and "list" in payload
            else _records(payload)
        )
        default_cat = params.get("productType") or params.get("category") or "FUTURES"
        for record in records:
            if not isinstance(record, dict):
                continue
            symbol = _identifier(record.get("symbol"))
            raw_total = _amount(record.get("total"))
            if symbol is None or raw_total is None or Decimal(raw_total) == 0:
                continue
            total = Decimal(raw_total)
            raw_side = str(record.get("holdSide") or record.get("posSide") or "").lower()
            side = raw_side if raw_side in {"long", "short"} else ("long" if total > 0 else "short")
            cat = _identifier(record.get("category")) or _identifier(default_cat) or "FUTURES"
            output.append(
                {
                    "symbol": symbol,
                    "side": side,
                    "size": _abs_amount(raw_total),
                    "entry_price": (
                        _positive_amount(record.get("openPriceAvg"))
                        or _positive_amount(record.get("avgPrice"))
                    ),
                    "mark_price": _positive_amount(record.get("markPrice")),
                    "liq_price": _positive_amount(record.get("liquidationPrice")),
                    "unrealized_pnl": (
                        _amount(record.get("unrealizedPL"))
                        if _amount(record.get("unrealizedPL")) is not None
                        else _amount(record.get("unrealisedPnl"))
                    ),
                    "pnl_currency": _identifier(record.get("marginCoin")),
                    "notional": None,
                    "margin": (
                        _positive_amount(record.get("marginSize"))
                        or _positive_amount(record.get("positionBalance"))
                    ),
                    "leverage": _positive_amount(record.get("leverage")),
                    "margin_mode": _margin_mode(record.get("marginMode")),
                    "category": cat,
                    "source": endpoint.path,
                }
            )
    elif route == ("bybit", "/v5/position/list"):
        cat = _identifier(params.get("category", "linear")) or "linear"
        settle = _identifier(params.get("settleCoin"))
        for record in _records(payload, "list"):
            if not isinstance(record, dict):
                continue
            symbol = _identifier(record.get("symbol"))
            raw_size = _amount(record.get("size"))
            if symbol is None or raw_size is None or Decimal(raw_size) == 0:
                continue
            raw_side = str(record.get("side", "")).lower()
            side = (
                "long"
                if raw_side in {"buy", "long"}
                else "short"
                if raw_side in {"sell", "short"}
                else "net"
            )
            tmode = str(record.get("tradeMode", ""))
            mmode = "isolated" if tmode == "1" else "cross" if tmode == "0" else None
            pnl_coin = settle or ("USD" if cat == "inverse" else "USDT")
            output.append(
                {
                    "symbol": symbol,
                    "side": side,
                    "size": _abs_amount(raw_size),
                    "entry_price": _positive_amount(record.get("avgPrice")),
                    "mark_price": _positive_amount(record.get("markPrice")),
                    "liq_price": _positive_amount(record.get("liqPrice")),
                    "unrealized_pnl": _amount(record.get("unrealisedPnl")),
                    "pnl_currency": pnl_coin,
                    "notional": _abs_amount(record.get("positionValue")),
                    "margin": _positive_amount(record.get("positionIM")),
                    "leverage": _positive_amount(record.get("leverage")),
                    "margin_mode": mmode,
                    "category": f"{cat}-{pnl_coin}",
                    "source": endpoint.path,
                }
            )
    elif route in {
        ("gate", "/api/v4/futures/usdt/positions"),
        ("gate", "/api/v4/futures/btc/positions"),
    }:
        is_btc = "/btc/" in endpoint.path
        pnl_coin = "BTC" if is_btc else "USDT"
        for record in _records(payload):
            if not isinstance(record, dict):
                continue
            symbol = _identifier(record.get("contract"))
            raw_size = _amount(record.get("size"))
            if symbol is None or raw_size is None or Decimal(raw_size) == 0:
                continue
            size_dec = Decimal(raw_size)
            raw_lev = _amount(record.get("leverage"))
            is_cross = raw_lev == "0"
            lev = (
                _positive_amount(record.get("cross_leverage_limit"))
                if is_cross
                else _positive_amount(record.get("leverage"))
            )
            output.append(
                {
                    "symbol": symbol,
                    "side": "long" if size_dec > 0 else "short",
                    "size": _abs_amount(raw_size),
                    "entry_price": _positive_amount(record.get("entry_price")),
                    "mark_price": _positive_amount(record.get("mark_price")),
                    "liq_price": _positive_amount(record.get("liq_price")),
                    "unrealized_pnl": _amount(record.get("unrealised_pnl")),
                    "pnl_currency": pnl_coin,
                    "notional": _abs_amount(record.get("value")),
                    "margin": _positive_amount(
                        record.get("margin") or record.get("initial_margin")
                    ),
                    "leverage": lev,
                    "margin_mode": "cross" if is_cross else ("isolated" if raw_lev else None),
                    "category": f"{pnl_coin}-FUTURES",
                    "source": endpoint.path,
                }
            )
    return output


def normalized_anchor_evidence(endpoint: Endpoint, payload: Any) -> dict[str, str]:
    """Extract Bitget anchors/categories only; never synthesize a total or USD FX.

    Classic category balances are not proven disjoint. Repeated categories are
    omitted as ambiguous, not overwritten or summed. UTA's documented payload is
    an object, not a list of account books.
    """
    payload = _payload(endpoint, payload)
    route = endpoint.exchange, endpoint.path
    if route == ("bitget", "/api/v3/account/assets") and isinstance(payload, dict):
        return {
            field: value
            for field in ("accountEquity", "usdtEquity")
            if (value := _amount(payload.get(field))) is not None
        }
    if route == ("binance", "/sapi/v1/asset/wallet/balance"):
        output: dict[str, str] = {}
        seen: set[str] = set()
        duplicated: set[str] = set()
        for record in _records(payload):
            if not isinstance(record, dict):
                continue
            wallet_name = record.get("walletName")
            slug = _BINANCE_WALLETS.get(wallet_name) if isinstance(wallet_name, str) else None
            if slug is None:
                continue
            field = f"wallet.{slug}.usdtBalance"
            if slug in seen:
                duplicated.add(field)
            seen.add(slug)
            value = _amount(record.get("balance"))
            if value is not None and (record.get("activate") is True or Decimal(value) != 0):
                output[field] = value
        return {field: value for field, value in output.items() if field not in duplicated}
    if route == ("gate", "/api/v4/wallet/total_balance") and isinstance(payload, dict):
        output = {}
        total = payload.get("total")
        if (
            isinstance(total, dict)
            and total.get("currency") == "USDT"
            and (value := _amount(total.get("amount"))) is not None
        ):
            output["walletTotal.usdtBalance"] = value
        details = payload.get("details")
        if isinstance(details, dict):
            for category, record in details.items():
                if (
                    category in _GATE_CATEGORIES
                    and isinstance(record, dict)
                    and record.get("currency") == "USDT"
                    and (value := _amount(record.get("amount"))) is not None
                ):
                    output[f"details.{category}.usdtBalance"] = value
        return output
    if route == ("ibkr", "/AccountManagement/FlexWebService/GetStatement") and isinstance(
        payload, dict
    ):
        output = {}
        base_ccy = _identifier(payload.get("base_currency")) or "USD"
        eq_rows = payload.get("equity_summary", [])
        if isinstance(eq_rows, list) and eq_rows:
            sorted_eq = sorted(
                (r for r in eq_rows if isinstance(r, dict)),
                key=lambda r: str(r.get("reportDate", "")),
            )
            latest_eq = sorted_eq[-1]
            ccy = _identifier(latest_eq.get("currency")) or base_ccy
            if (val := _amount(latest_eq.get("total"))) is not None:
                output[f"ibkr.nav.{ccy}"] = val
            for src_key, dst_key in (
                ("cash", "cashTotal"),
                ("stock", "stockValue"),
                ("options", "optionsValue"),
                ("bonds", "bondsValue"),
            ):
                if (val := _amount(latest_eq.get(src_key))) is not None and Decimal(val) != 0:
                    output[f"ibkr.{dst_key}.{ccy}"] = val
        cash_rows = payload.get("cash_report", [])
        base_cash: Decimal | None = None
        if isinstance(cash_rows, list):
            for record in cash_rows:
                if not isinstance(record, dict):
                    continue
                ccy = _identifier(record.get("currency"))
                val = _amount(record.get("endingCash"))
                if ccy is None or val is None:
                    continue
                if ccy == "BASE_SUMMARY":
                    base_cash = Decimal(val)
                elif Decimal(val) != 0:
                    output[f"ibkr.cash.{ccy}"] = val
        if not any(k.startswith("ibkr.nav.") for k in output):
            pos_rows = payload.get("open_positions", [])
            if isinstance(pos_rows, list):
                has_summary = any(
                    isinstance(r, dict) and r.get("levelOfDetail") == "SUMMARY" for r in pos_rows
                )
                pos_sum = Decimal(0)
                ok = True
                for record in pos_rows:
                    if not isinstance(record, dict):
                        continue
                    if has_summary and record.get("levelOfDetail") not in (None, "SUMMARY"):
                        continue
                    mv = _amount(record.get("positionValue"))
                    if mv is None:
                        ok = False
                        break
                    p_ccy = _identifier(record.get("currency")) or base_ccy
                    fx_raw = _amount(record.get("fxRateToBase"))
                    if p_ccy == base_ccy:
                        pos_sum += Decimal(mv)
                    elif fx_raw is not None:
                        pos_sum += Decimal(mv) * Decimal(fx_raw)
                    else:
                        ok = False
                        break
                if ok and (base_cash is not None or pos_rows):
                    total = (base_cash or Decimal(0)) + pos_sum
                    output[f"ibkr.nav.{base_ccy}"] = _amount(total) or "0"
        raw_date = payload.get("report_date")
        if isinstance(raw_date, str):
            digits = raw_date.replace("-", "")
            if digits.isdigit() and len(digits) == 8:
                output["ibkr.reportDate"] = digits
        conv_rows = payload.get("conversion_rates", [])
        if isinstance(conv_rows, list):
            for record in conv_rows:
                if not isinstance(record, dict):
                    continue
                if record.get("fromCurrency") == "USD" and record.get("toCurrency") == "JPY":
                    if (rate := _positive_amount(record.get("rate"))) is not None:
                        output["ibkr.fx.USDJPY"] = rate
        return output
    if route != ("bitget", "/api/v2/account/all-account-balance"):
        return {}
    output: dict[str, str] = {}
    seen: set[str] = set()
    duplicated: set[str] = set()
    for record in _records(payload):
        if not isinstance(record, dict):
            continue
        category = _identifier(record.get("accountType"))
        if category not in _CLASSIC_CATEGORIES:
            continue
        field = f"accountType.{category}.usdtBalance"
        if category in seen:
            duplicated.add(field)
        seen.add(category)
        if (value := _amount(record.get("usdtBalance"))) is not None:
            output[field] = value
    return {field: value for field, value in output.items() if field not in duplicated}
