import base64
import hashlib
import hmac
from dataclasses import replace
from decimal import Decimal

import httpx
import pytest
from app import catalog
from app.catalog import Endpoint
from app.models import ProbeError
from app.transport import SignedTransport


@pytest.fixture
def permission_endpoint(monkeypatch):
    endpoint = Endpoint(
        "permissions",
        "bybit",
        ("unified",),
        "permissions",
        "api.bybit.com",
        "/v5/user/query-api",
        docs="https://official.example/doc",
    )
    monkeypatch.setattr(catalog, "ENDPOINTS", (endpoint,))
    return endpoint


def test_signed_get_no_mutations(account, credentials, permission_endpoint):
    requests = []

    def handler(request):
        requests.append(request)
        return httpx.Response(
            200, json={"retCode": 0, "result": {"readOnly": 1, "permissions": {}}}
        )

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        transport = SignedTransport(account, credentials, client, clock=lambda: 1700000000)
        assert transport.get(permission_endpoint)["readOnly"] == 1
    assert requests[0].method == "GET"
    assert requests[0].url.host == "api.bybit.com"
    message = b"1700000000000synthetic-key5000"
    assert (
        requests[0].headers["X-BAPI-SIGN"]
        == hmac.new(b"synthetic-secret", message, hashlib.sha256).hexdigest()
    )


def test_asset_reads_blocked_before_permissions(
    account, credentials, permission_endpoint, monkeypatch
):
    endpoint = replace(
        permission_endpoint, name="wallet", kind="balances", path="/v5/account/wallet-balance"
    )
    monkeypatch.setattr(catalog, "ENDPOINTS", (permission_endpoint, endpoint))
    with httpx.Client(
        transport=httpx.MockTransport(lambda request: pytest.fail("network forbidden"))
    ) as client:
        with pytest.raises(ProbeError, match="permissions_not_verified"):
            SignedTransport(account, credentials, client).get(endpoint)


def test_unallowlisted_endpoint_is_blocked(account, credentials, permission_endpoint):
    endpoint = replace(permission_endpoint, path="/v5/asset/withdraw/create")
    with httpx.Client(
        transport=httpx.MockTransport(lambda request: pytest.fail("network forbidden"))
    ) as client:
        with pytest.raises(ProbeError, match="endpoint_not_allowlisted"):
            SignedTransport(account, credentials, client).get(endpoint)


@pytest.mark.parametrize(
    "status,code",
    [
        (302, "redirect_refused"),
        (429, "rate_limited"),
        (418, "rate_limited"),
        (401, "authentication_failed"),
        (403, "authentication_failed"),
        (500, "temporarily_unavailable"),
    ],
)
def test_http_failures_are_safe_codes(account, credentials, permission_endpoint, status, code):
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                status, text="synthetic-secret", headers={"Location": "https://untrusted.example"}
            )
        )
    ) as client:
        with pytest.raises(ProbeError, match=code) as error:
            SignedTransport(account, credentials, client).get(permission_endpoint)
    assert "synthetic-secret" not in str(error.value)


def test_exchange_failure_not_http_success(account, credentials, permission_endpoint):
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(200, json={"retCode": 10003, "retMsg": "synthetic-key"})
        )
    ) as client:
        with pytest.raises(ProbeError, match="exchange_request_rejected"):
            SignedTransport(account, credentials, client).get(permission_endpoint)


def test_json_numbers_keep_decimal(account, credentials, permission_endpoint):
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, content=b'{"retCode":0,"result":{"value":0.1234567890123456789}}'
            )
        )
    ) as client:
        value = SignedTransport(account, credentials, client).get(permission_endpoint)["value"]
    assert value == Decimal("0.1234567890123456789")


@pytest.mark.parametrize(
    "exchange,host,path",
    [
        ("binance", "api.binance.com", "/sapi/v1/account/apiRestrictions"),
        ("bitget", "api.bitget.com", "/api/v2/spot/account/info"),
        ("gate", "api.gateio.ws", "/api/v4/account/detail"),
    ],
)
def test_other_signature_formats(account, credentials, exchange, host, path):
    account = replace(account, exchange=exchange)
    endpoint = Endpoint(
        "permission",
        exchange,
        ("unified",),
        "permissions",
        host,
        path,
        params=(("limit", "10"),),
        docs="https://official.example/doc",
    )
    transport = SignedTransport(account, credentials, clock=lambda: 1700000000)
    try:
        headers, query = transport._sign(endpoint)
    finally:
        transport.close()
    if exchange == "binance":
        signed = "limit=10&timestamp=1700000000000&recvWindow=5000"
        expected = hmac.new(b"synthetic-secret", signed.encode(), hashlib.sha256).hexdigest()
        assert query == f"{signed}&signature={expected}"
    elif exchange == "bitget":
        message = f"1700000000000GET{path}?limit=10".encode()
        expected = base64.b64encode(
            hmac.new(b"synthetic-secret", message, hashlib.sha256).digest()
        ).decode()
        assert headers["ACCESS-SIGN"] == expected
    else:
        message = f"GET\n{path}\nlimit=10\n{hashlib.sha512(b'').hexdigest()}\n1700000000".encode()
        assert headers["SIGN"] == hmac.new(b"synthetic-secret", message, hashlib.sha512).hexdigest()
