import json
import os
from pathlib import Path

import pytest
from app.models import AccountResult, RunReport
from app.report import write_report
from app.secrets import CredentialError, Credentials, MacOSKeychain
from probes.cli import main

ROOT = Path(__file__).resolve().parents[2]


class MemoryKeychain:
    def __init__(self):
        self.records = {}

    def get_password(self, service, username):
        return self.records.get((service, username))

    def set_password(self, service, username, value):
        self.records[(service, username)] = value


def test_credential_repr_is_redacted(credentials):
    assert "synthetic" not in repr(credentials)


def test_keychain_save_readback_and_explicit_replace(account, credentials, monkeypatch):
    backend = MemoryKeychain()
    monkeypatch.setattr(MacOSKeychain, "_backend", lambda self: backend)
    store = MacOSKeychain()
    store.set(account, credentials)
    assert store.get(account) == credentials
    with pytest.raises(CredentialError, match="record_exists"):
        store.set(account, credentials)
    store.set(account, Credentials("other-key", "other-secret"), replace=True)
    assert store.get(account).api_key == "other-key"


def test_keychain_missing_and_invalid_records(account, monkeypatch):
    backend = MemoryKeychain()
    monkeypatch.setattr(MacOSKeychain, "_backend", lambda self: backend)
    with pytest.raises(CredentialError, match="credentials_missing"):
        MacOSKeychain().get(account)
    backend.records[(account.keychain_service, "credentials")] = '{"secret":"do-not-echo"}'
    with pytest.raises(CredentialError) as error:
        MacOSKeychain().get(account)
    assert "do-not-echo" not in str(error.value)


def test_non_macos_has_no_plaintext_fallback(monkeypatch):
    monkeypatch.setattr("app.secrets.sys.platform", "linux")
    with pytest.raises(CredentialError, match="macos_keychain_required"):
        MacOSKeychain._backend()


def report():
    return RunReport(
        "synthetic-run",
        "2026-12-16T00:00:00+00:00",
        False,
        [AccountResult("bybit", "bybit", "unified")],
    )


def test_reports_private_and_never_overwritten(tmp_path):
    directory = write_report(report(), tmp_path / "reports")
    assert os.stat(directory).st_mode & 0o777 == 0o700
    assert os.stat(directory / "report.json").st_mode & 0o777 == 0o600
    assert (
        json.loads((directory / "report.json").read_text())["gate_one"]
        == "pending_user_confirmation"
    )
    with pytest.raises(FileExistsError):
        write_report(report(), tmp_path / "reports")
    assert "离线计划" in (directory / "report.md").read_text()


def test_report_root_symlink_refused(tmp_path):
    real = tmp_path / "real"
    real.mkdir()
    linked = tmp_path / "linked"
    linked.symlink_to(real, target_is_directory=True)
    with pytest.raises(ValueError, match="symbolic"):
        write_report(report(), linked)
    assert list(real.iterdir()) == []


def test_cli_plan_runs_offline_and_writes_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(MacOSKeychain, "get", lambda *args: pytest.fail("keychain forbidden"))
    assert (
        main(
            [
                "plan",
                "--config",
                str(ROOT / "accounts.example.yaml"),
                "--output",
                str(tmp_path / "reports"),
            ]
        )
        == 0
    )
    assert "Gate 1: pending" in capsys.readouterr().out
    files = list((tmp_path / "reports").glob("*/report.json"))
    payload = json.loads(files[0].read_text())
    assert len(payload["accounts"]) == 5
    assert not payload["live"]


@pytest.mark.parametrize(
    "args", [["probe"], ["probe", "--live"], ["probe", "--account", "bybit"], ["credentials"]]
)
def test_cli_requires_explicit_live_and_local_tty(args, capsys):
    assert main(args) == 2
    assert capsys.readouterr().err


def test_cli_missing_config_has_safe_message(tmp_path, capsys):
    assert main(["plan", "--config", str(tmp_path / "secret-path")]) == 2
    assert "secret-path" not in capsys.readouterr().err


def test_cli_live_missing_keys_nonzero_and_real_blocked_report(tmp_path, monkeypatch):
    from app import catalog
    from app.catalog import Endpoint

    monkeypatch.setattr(
        catalog,
        "ENDPOINTS",
        (
            Endpoint(
                "permission",
                "bybit",
                ("unified",),
                "permissions",
                "api.bybit.com",
                "/v5/user/query-api",
                docs="https://official.example/permission",
            ),
        ),
    )

    def missing(self, account):
        raise CredentialError("credentials_missing")

    monkeypatch.setattr(MacOSKeychain, "get", missing)
    result = main(
        [
            "probe",
            "--live",
            "--account",
            "bybit",
            "--config",
            str(ROOT / "accounts.example.yaml"),
            "--output",
            str(tmp_path / "reports"),
        ]
    )
    assert result == 3
    payload = json.loads(next((tmp_path / "reports").glob("*/report.json")).read_text())
    assert payload["live"]
    assert payload["accounts"][0]["blockers"] == ["credentials_missing"]
