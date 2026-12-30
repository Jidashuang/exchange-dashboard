"""Explicitly synthetic fixtures; these tests do not establish live coverage."""

from decimal import Decimal

import pytest
from app.catalog import Endpoint
from app.holdings import normalize_holdings, normalized_anchor_evidence


def endpoint(exchange: str, path: str) -> Endpoint:
    return Endpoint("synthetic", exchange, ("unified",), "balances", "example.invalid", path)


def amounts(rows: list[dict[str, str | None]]) -> dict[str | None, str | None]:
    return {row["field"]: row["amount"] for row in rows}


def test_bybit_wallet_fields_are_non_additive_evidence():
    source = endpoint("bybit", "/v5/account/wallet-balance")
    rows = normalize_holdings(
        source,
        {
            "result": {
                "list": [
                    {
                        "coin": [
                            {
                                "coin": "BTC",
                                "equity": "1.2000",
                                "walletBalance": "2.00",
                                "usdValue": "100.00",
                                "borrowAmount": "0.8",
                                "spotBorrow": "0.5",
                                "accruedInterest": "0.01",
                                "privateNote": "must not persist",
                            }
                        ]
                    },
                    {"coin": [{"coin": "BTC", "equity": "999"}]},
                ]
            }
        },
    )
    assert amounts(rows) == {
        "equity": "1.2",
        "walletBalance": "2",
        "usdValue": "100",
        "borrowAmount": "0.8",
        "spotBorrow": "0.5",
        "accruedInterest": "0.01",
    }
    usd = next(row for row in rows if row["field"] == "usdValue")
    assert usd["semantics"] == "wallet_usd_value_not_net_equity"
    assert usd["currency"] == "USD"
    assert rows[0]["currency"] == "BTC"
    assert rows[0]["source_record"] == "list.0.coin.0"
    assert all(row["source"] == source.path for row in rows)
    assert "privateNote" not in str(rows)
    assert all(value is None or isinstance(value, str) for row in rows for value in row.values())


@pytest.mark.parametrize(
    "value",
    [None, True, False, 1.25, float("nan"), "NaN", "Infinity", "-Infinity", "", "oops", "1e999999"],
)
def test_missing_or_invalid_numeric_fields_are_omitted(value):
    source = endpoint("bybit", "/v5/account/wallet-balance")
    rows = normalize_holdings(source, {"list": [{"coin": [{"coin": "USDT", "equity": value}]}]})
    assert rows == []


@pytest.mark.parametrize("value,expected", [("0", "0"), ("-0.00", "0"), ("1.20e-3", "0.0012")])
def test_canonical_decimal_values(value, expected):
    rows = normalize_holdings(
        endpoint("bybit", "/v5/earn/position"),
        {"list": [{"coin": "USDT", "amount": value, "productId": "synthetic-1"}]},
    )
    assert rows[0]["amount"] == expected


def test_binance_pm_keeps_liabilities_and_pnl_in_native_coin():
    rows = normalize_holdings(
        endpoint("binance", "/papi/v1/balance"),
        [
            {
                "asset": "ETH",
                "totalWalletBalance": "10",
                "negativeBalance": "2",
                "umUnrealizedPNL": "-1.50",
                "cmUnrealizedPNL": "",
                "crossMarginBorrowed": "3",
                "crossMarginInterest": "0.25",
            }
        ],
    )
    assert amounts(rows) == {
        "totalWalletBalance": "10",
        "negativeBalance": "2",
        "umUnrealizedPNL": "-1.5",
        "crossMarginBorrowed": "3",
        "crossMarginInterest": "0.25",
    }
    assert all(row["currency"] == "ETH" for row in rows)
    assert "total" not in amounts(rows)


def test_bitget_classic_spot_never_sums_or_guesses_missing_fields():
    rows = normalize_holdings(
        endpoint("bitget", "/api/v2/spot/account/assets"),
        {"data": [{"coin": "USDT", "available": "1", "frozen": "2", "locked": None}]},
    )
    assert amounts(rows) == {"available": "1", "frozen": "2"}
    assert all(row["scope"] == "classic_spot" for row in rows)


def test_bitget_uta_documented_nested_assets_and_anchors():
    source = endpoint("bitget", "/api/v3/account/assets")
    payload = {
        "data": {
            "accountEquity": "12.50",
            "usdtEquity": "12.55",
            "effEquity": "3",
            "assets": [
                {
                    "coin": "USDT",
                    "equity": "10",
                    "available": "9",
                    "locked": "1",
                    "usdValue": "9.95",
                    "debt": "2",
                }
            ],
        }
    }
    rows = normalize_holdings(source, payload)
    assert amounts(rows) == {
        "equity": "10",
        "available": "9",
        "locked": "1",
        "usdValue": "9.95",
        "debt": "2",
    }
    usd = next(row for row in rows if row["field"] == "usdValue")
    assert usd["currency"] == "USD"
    assert usd["semantics"] == "coin_equity_usd_value"
    assert normalized_anchor_evidence(source, payload) == {
        "accountEquity": "12.5",
        "usdtEquity": "12.55",
    }
    assert normalize_holdings(source, [payload["data"]]) == []
    assert normalized_anchor_evidence(source, [payload["data"]]) == {}


def test_earn_zero_redeemed_amount_remains_zero_evidence_not_active_claim():
    rows = normalize_holdings(
        endpoint("bybit", "/v5/earn/position"),
        {
            "list": [
                {
                    "coin": "USDT",
                    "productId": "synthetic-1",
                    "amount": "0.0000",
                    "availableAmount": "0",
                    "claimableYield": "0",
                    "totalPnl": "999",
                    "orderId": "private-order",
                }
            ]
        },
    )
    assert amounts(rows) == {"amount": "0", "availableAmount": "0", "claimableYield": "0"}
    assert all(row["product_id"] == "synthetic-1" for row in rows)
    assert "private-order" not in str(rows)
    assert "active" not in str(rows)


def test_documented_binance_and_bitget_earn_amount_fields():
    rows = normalize_holdings(
        endpoint("binance", "/sapi/v1/simple-earn/flexible/position"),
        {"rows": [{"asset": "USDT", "totalAmount": "5", "collateralAmount": "2"}]},
    )
    assert amounts(rows) == {"totalAmount": "5", "collateralAmount": "2"}
    rows = normalize_holdings(
        endpoint("bitget", "/api/v2/earn/savings/assets"),
        {"data": {"resultList": [{"productCoin": "BTC", "holdAmount": "0.2", "amount": "9"}]}},
    )
    assert amounts(rows) == {"holdAmount": "0.2"}
    assert rows[0]["asset"] == "BTC"


@pytest.mark.parametrize(
    "asset", ["<script>alert(1)</script>", "BTC\n", " BTC", "../BTC", "🪙", ""]
)
def test_malicious_or_invalid_asset_identifiers_are_dropped(asset):
    assert (
        normalize_holdings(
            endpoint("binance", "/papi/v1/balance"), [{"asset": asset, "totalWalletBalance": "1"}]
        )
        == []
    )


def test_untrusted_product_id_is_not_retained():
    rows = normalize_holdings(
        endpoint("bybit", "/v5/earn/position"),
        {"list": [{"coin": "USDT", "amount": "1", "productId": "<img onerror=evil>"}]},
    )
    assert rows[0]["product_id"] is None


def test_classic_categories_are_separate_usdt_evidence_not_total():
    source = endpoint("bitget", "/api/v2/account/all-account-balance")
    assert normalized_anchor_evidence(
        source,
        {
            "data": [
                {"accountType": "spot", "usdtBalance": "10.00"},
                {"accountType": "earn", "usdtBalance": "20"},
                {"accountType": "funding", "usdtBalance": "0"},
                {"accountType": "margin", "usdtBalance": None},
                {"accountType": "<script>", "usdtBalance": "999"},
            ]
        },
    ) == {
        "accountType.spot.usdtBalance": "10",
        "accountType.earn.usdtBalance": "20",
        "accountType.funding.usdtBalance": "0",
    }
    assert (
        normalized_anchor_evidence(
            source,
            [
                {"accountType": "spot", "usdtBalance": "1"},
                {"accountType": "spot", "usdtBalance": "2"},
            ],
        )
        == {}
    )


@pytest.mark.parametrize("payload", [None, "raw", 1, [], {}, {"list": None}, {"list": [None]}])
def test_unknown_or_malformed_payloads_do_not_fabricate_holdings(payload):
    assert normalize_holdings(endpoint("bybit", "/v5/account/wallet-balance"), payload) == []
    assert normalize_holdings(endpoint("unknown", "/unknown"), payload) == []
    assert normalized_anchor_evidence(endpoint("unknown", "/unknown"), payload) == {}


def test_decimal_objects_are_canonical_and_nonfinite_is_omitted():
    rows = normalize_holdings(
        endpoint("binance", "/papi/v1/balance"),
        [
            {
                "asset": "BTC",
                "totalWalletBalance": Decimal("1.2300"),
                "negativeBalance": Decimal("NaN"),
            }
        ],
    )
    assert amounts(rows) == {"totalWalletBalance": "1.23"}
