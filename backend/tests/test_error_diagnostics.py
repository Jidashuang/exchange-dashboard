"""Synthetic regression tests: keep numeric API errors, never raw private messages."""

import json

import httpx
import pytest
from app import catalog
from app.catalog import Endpoint
from app.models import AccountResult, EndpointResult, ProbeError, RunReport
from app.report import write_report
from app.transport import SignedTransport
from probes.runner import ProbeRunner


@pytest.fixture
def permission_endpoint(monkeypatch):
    endpoint = Endpoint(
        "permissions",
        "bybit",
        ("unified",),
        "permissions",
        "api.bybit.com",
        "/v5/user/query-api",
        docs="https://official.example/permissions",
    )
    monkeypatch.setattr(catalog, "ENDPOINTS", (endpoint,))
    return endpoint


@pytest.mark.parametrize(
    "status,body,expected",
    [
        (
            400,
            {"code": -2015, "msg": "synthetic-private-message"},
            {"http_status": "400", "exchange_error_code": "-2015"},
        ),
        (
            400,
            {"code": "40018", "msg": "synthetic-private-message"},
            {"http_status": "400", "exchange_error_code": "40018"},
        ),
        (
            200,
            {"retCode": 10010, "retMsg": "synthetic-private-message"},
            {"http_status": "200", "exchange_error_code": "10010"},
        ),
        (
            403,
            {"label": "FORBIDDEN", "message": "synthetic-private-message"},
            {"http_status": "403", "exchange_error_label": "FORBIDDEN"},
        ),
    ],
)
def test_failed_requests_keep_only_safe_codes(
    account,
    credentials,
    permission_endpoint,
    status,
    body,
    expected,
):
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(status, json=body),
        )
    ) as client:
        with pytest.raises(ProbeError) as error:
            SignedTransport(account, credentials, client).get(permission_endpoint)
    assert error.value.diagnostics == expected
    assert "synthetic-private-message" not in repr(error.value.diagnostics)
    assert "synthetic-private-message" not in str(error.value)


@pytest.mark.parametrize("unsafe_code", ["synthetic-key", True, "1" * 40])
def test_non_numeric_or_unbounded_error_values_not_copied(
    account,
    credentials,
    permission_endpoint,
    unsafe_code,
):
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                400,
                json={"code": unsafe_code, "msg": credentials.secret, "label": credentials.api_key},
            )
        )
    ) as client:
        with pytest.raises(ProbeError) as error:
            SignedTransport(account, credentials, client).get(permission_endpoint)
    assert error.value.diagnostics == {"http_status": "400"}
    assert credentials.secret not in repr(error.value.diagnostics)
    assert credentials.api_key not in repr(error.value.diagnostics)


def test_runner_and_private_report_preserve_codes_not_error_text(
    account,
    credentials,
    permission_endpoint,
    tmp_path,
):
    class Store:
        def get(self, selected):
            return credentials

    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200,
                json={"retCode": 10010, "retMsg": credentials.secret},
            )
        )
    ) as client:
        result = ProbeRunner(
            Store(),
            lambda selected, keys: SignedTransport(selected, keys, client),
        ).run((account,), live=True)
    endpoint = result.accounts[0].endpoints[0]
    assert result.accounts[0].status == "blocked"
    assert endpoint.diagnostics == {"http_status": "200", "exchange_error_code": "10010"}
    directory = write_report(result, tmp_path / "reports")
    data = json.loads((directory / "report.json").read_text())
    assert data["accounts"][0]["endpoints"][0]["diagnostics"]["exchange_error_code"] == "10010"
    text = (directory / "report.md").read_text()
    assert "安全诊断" in text and "10010" in text
    assert credentials.secret not in text


def test_diagnostics_separate_from_financial_evidence(tmp_path):
    result = EndpointResult(
        "permissions",
        "/v5/user/query-api",
        "failed",
        diagnostics={"http_status": "200", "exchange_error_code": "10010"},
    )
    report = RunReport(
        "safe-error-run",
        "2026-12-16T00:00:00+00:00",
        True,
        [AccountResult("bybit", "bybit", "unified", endpoints=[result])],
    )
    directory = write_report(report, tmp_path / "reports")
    text = (directory / "report.md").read_text()
    assert "安全诊断" in text
    assert "API 原始数值" not in text
