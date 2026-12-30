"""Credential entry must fail closed if hidden terminal input cannot be guaranteed."""

import getpass
import warnings
from pathlib import Path

import httpx
import pytest
from app.secrets import MacOSKeychain
from app.transport import SignedTransport
from probes.cli import main

ROOT = Path(__file__).resolve().parents[2]


def test_keychain_setup_refuses_echo_fallback(monkeypatch, capsys):
    monkeypatch.setattr("probes.cli.sys.stdin.isatty", lambda: True)

    def cannot_hide(prompt):
        warnings.warn("synthetic warning", getpass.GetPassWarning, stacklevel=2)
        pytest.fail("fallback must not proceed")

    monkeypatch.setattr("probes.cli.getpass.getpass", cannot_hide)
    monkeypatch.setattr(MacOSKeychain, "set", lambda *args, **kwargs: pytest.fail("must not store"))
    assert (
        main(
            [
                "credentials",
                "--config",
                str(ROOT / "accounts.example.yaml"),
                "--account",
                "bybit",
                "--confirm-read-only",
            ]
        )
        == 2
    )
    assert "Blocked:" in capsys.readouterr().err


@pytest.mark.parametrize("ret_code", [False, "0", None])
def test_bybit_business_success_code_is_not_coerced(account, credentials, monkeypatch, ret_code):
    from app import catalog
    from app.catalog import Endpoint
    from app.models import ProbeError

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
    with httpx.Client(
        transport=httpx.MockTransport(
            lambda request: httpx.Response(
                200, json={"retCode": ret_code, "result": {"readOnly": 1}}
            )
        )
    ) as client:
        with pytest.raises(ProbeError, match="exchange_request_rejected"):
            SignedTransport(account, credentials, client).get(endpoint)
