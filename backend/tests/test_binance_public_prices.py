"""Synthetic public market-data transport and schema checks."""

from dataclasses import replace

import httpx
import pytest
from app.catalog import for_account
from app.models import ProbeError
from app.transport import SignedTransport
from probes.runner import endpoint_evidence


def test_public_binance_tickers_are_get_without_credentials_and_still_permission_gated(
    account, credentials
):
    account = replace(account, exchange="binance")
    endpoint = next(e for e in for_account(account) if e.name == "spot_prices")
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(200, json=[{"symbol": "WBETHETH", "price": "1.1"}])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        transport = SignedTransport(account, credentials, client)
        with pytest.raises(ProbeError, match="permissions_not_verified"):
            transport.get(endpoint)
        assert requests == []
        transport.permissions_verified = True
        result = endpoint_evidence(endpoint, transport.get(endpoint))
    assert result.numeric_evidence == {"WBETHETH.lastPrice": "1.1"}
    assert requests[0].method == "GET"
    assert "X-MBX-APIKEY" not in requests[0].headers
    assert "signature" not in requests[0].url.params
    assert "timestamp" not in requests[0].url.params


def test_binance_price_schema_keeps_cross_quotes_not_raw_fields_or_ambiguous_prices(account):
    account = replace(account, exchange="binance")
    endpoint = next(e for e in for_account(account) if e.name == "spot_prices")
    result = endpoint_evidence(
        endpoint,
        [
            {"symbol": "WBETHETH", "price": "1.1", "ignore": "do-not-retain"},
            {"symbol": "ETHUSDT", "price": "2000"},
            {"symbol": "BADUSDT", "price": "NaN"},
            {"symbol": "DUPUSDT", "price": "1"},
            {"symbol": "DUPUSDT", "price": "2"},
            {"symbol": "<invalid>USDT", "price": "5"},
        ],
    )
    assert result.numeric_evidence == {"WBETHETH.lastPrice": "1.1", "ETHUSDT.lastPrice": "2000"}
    assert "do-not-retain" not in repr(result)
    assert endpoint_evidence(endpoint, {"unexpected": []}).status == "schema_unknown"


def test_24h_change_extraction_across_four_exchanges_and_duplicate_cleanup(account):
    binance = replace(account, exchange="binance")
    b_ep = next(e for e in for_account(binance) if e.name == "spot_prices")
    assert b_ep.path == "/api/v3/ticker/24hr"
    b_res = endpoint_evidence(
        b_ep,
        [
            {"symbol": "BTCUSDT", "lastPrice": "50000", "priceChangePercent": "2.500"},
            {"symbol": "ETHUSDT", "lastPrice": "2000", "priceChangePercent": "NaN"},
            {"symbol": "DUPUSDT", "lastPrice": "1", "priceChangePercent": "5"},
            {"symbol": "DUPUSDT", "lastPrice": "2", "priceChangePercent": "-5"},
        ],
    )
    assert b_res.numeric_evidence == {
        "BTCUSDT.lastPrice": "50000",
        "BTCUSDT.change24hPct": "2.5",
        "ETHUSDT.lastPrice": "2000",
    }

    bybit = replace(account, exchange="bybit")
    by_ep = next(e for e in for_account(bybit) if e.name == "spot_prices")
    by_res = endpoint_evidence(
        by_ep,
        {
            "category": "spot",
            "list": [{"symbol": "SOLUSDT", "lastPrice": "100", "price24hPcnt": "0.0325"}],
        },
    )
    assert by_res.numeric_evidence == {
        "SOLUSDT.lastPrice": "100",
        "SOLUSDT.change24hPct": "3.25",
    }

    bitget = replace(account, exchange="bitget", mode="classic")
    bg_ep = next(e for e in for_account(bitget) if e.name == "spot_prices")
    bg_res = endpoint_evidence(
        bg_ep, [{"symbol": "ETHUSDT", "lastPr": "1500", "change24h": "-0.015"}]
    )
    assert bg_res.numeric_evidence == {
        "ETHUSDT.lastPrice": "1500",
        "ETHUSDT.change24hPct": "-1.5",
    }

    gate = replace(account, exchange="gate", mode="unified")
    g_ep = next(e for e in for_account(gate) if e.name == "spot_prices")
    g_res = endpoint_evidence(
        g_ep, [{"currency_pair": "GT_USDT", "last": "8.5", "change_percentage": "-1.20"}]
    )
    assert g_res.numeric_evidence == {
        "GTUSDT.lastPrice": "8.5",
        "GTUSDT.change24hPct": "-1.2",
    }
