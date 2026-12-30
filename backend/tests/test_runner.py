from dataclasses import replace
from decimal import Decimal

import pytest
from app import catalog
from app.catalog import Endpoint
from app.models import ProbeError, decimal_value
from app.secrets import CredentialError
from probes.runner import ProbeRunner, endpoint_evidence


class Store:
    def __init__(self, credentials=None, error=None):
        self.credentials = credentials
        self.error = error
        self.calls = 0

    def get(self, account):
        self.calls += 1
        if self.error:
            raise CredentialError(self.error)
        return self.credentials


@pytest.fixture
def endpoints(monkeypatch):
    permission = Endpoint(
        "permissions",
        "bybit",
        ("unified",),
        "permissions",
        "api.bybit.com",
        "/v5/user/query-api",
        docs="https://official.example/permission",
    )
    anchor = replace(
        permission,
        name="anchor",
        kind="anchor",
        path="/v5/asset/asset-overview",
        numeric_fields=("totalEquity",),
    )
    earn = replace(permission, name="earn", kind="earn", path="/v5/earn/position", paginated=True)
    monkeypatch.setattr(catalog, "ENDPOINTS", (permission, anchor, earn))
    return permission, anchor, earn


def test_offline_plan_never_opens_keychain_or_network(account, endpoints):
    store = Store(error="must_not_be_called")
    runner = ProbeRunner(store, transport_factory=lambda *args: pytest.fail("network forbidden"))
    report = runner.run((account,), live=False)
    assert store.calls == 0
    assert report.accounts[0].status == "not_probed"
    assert not report.accounts[0].coverage_verified
    assert report.gate_one == "pending_user_confirmation"


def test_missing_credentials_is_blocked_not_zero(account, endpoints):
    report = ProbeRunner(Store(error="credentials_missing")).run((account,), live=True)
    assert report.accounts[0].status == "blocked"
    assert report.accounts[0].blockers == ["credentials_missing"]
    assert report.accounts[0].endpoints == []


def test_missing_permission_endpoint_blocks_before_keychain(account, monkeypatch):
    monkeypatch.setattr(catalog, "ENDPOINTS", ())
    store = Store(error="must_not_be_called")
    report = ProbeRunner(store).run((account,), live=True)
    assert store.calls == 0
    assert report.accounts[0].permissions == "unknown"


class FakeTransport:
    def __init__(self, payloads):
        self.payloads = payloads
        self.calls = []
        self.permissions_verified = False
        self.closed = False

    def get(self, endpoint):
        self.calls.append(endpoint.name)
        value = self.payloads[endpoint.name]
        if isinstance(value, Exception):
            raise value
        return value

    def close(self):
        self.closed = True


@pytest.mark.parametrize("payload", [{"readOnly": 0, "permissions": {}}, {"readOnly": "1"}, {}])
def test_unsafe_or_unknown_permissions_prevent_asset_fetch(
    account, credentials, endpoints, payload
):
    transport = FakeTransport({"permissions": payload})
    report = ProbeRunner(Store(credentials), lambda *args: transport, lambda seconds: None).run(
        (account,), live=True
    )
    assert report.accounts[0].status == "blocked"
    assert transport.calls == ["permissions"]
    assert transport.closed


def test_readonly_probe_does_not_claim_gate_passed(account, credentials, endpoints):
    transport = FakeTransport(
        {
            "permissions": {
                "readOnly": 1,
                "permissions": {},
                "isMaster": True,
                "parentUid": "0",
                "uta": 1,
            },
            "anchor": {"totalEquity": "123.456789012345678901"},
            "earn": {"list": [{"ignored_account_identity": "synthetic-secret"}]},
        }
    )
    report = ProbeRunner(Store(credentials), lambda *args: transport, lambda seconds: None).run(
        (account,), live=True
    )
    assert transport.calls == ["permissions", "anchor", "earn"]
    assert transport.permissions_verified
    result = report.accounts[0]
    assert result.status == "probed"
    assert not result.mode_verified and not result.reconciled
    assert result.endpoints[1].numeric_evidence == {"totalEquity": "123.456789012345678901"}
    assert result.endpoints[2].pagination == "first_page_only_coverage_unverified"
    assert "synthetic-secret" not in repr(report)


def test_rate_limit_stops_remaining_requests(account, credentials, endpoints):
    transport = FakeTransport(
        {
            "permissions": {
                "readOnly": 1,
                "permissions": {},
                "isMaster": True,
                "parentUid": "0",
                "uta": 1,
            },
            "anchor": ProbeError("rate_limited"),
        }
    )
    report = ProbeRunner(Store(credentials), lambda *args: transport, lambda seconds: None).run(
        (account,), live=True
    )
    assert transport.calls == ["permissions", "anchor"]
    assert report.accounts[0].status == "partial"
    assert report.accounts[0].endpoints[-1].status == "skipped"


def test_failed_account_does_not_hide_other_account(account, credentials, endpoints):
    second = replace(account, id="bybit-2", key_ref="keychain:exchange-dashboard/bybit-2")

    class MixedStore:
        def get(self, selected):
            if selected.id == "bybit":
                raise CredentialError("credentials_missing")
            return credentials

    transport = FakeTransport({"permissions": {"readOnly": 0, "permissions": {}}})
    report = ProbeRunner(MixedStore(), lambda *args: transport).run((account, second), live=True)
    assert len(report.accounts) == 2
    assert report.accounts[1].blockers == ["key_allows_writes"]


def test_missing_anchor_is_not_zero(endpoints):
    result = endpoint_evidence(endpoints[1], {})
    assert result.status == "scope_unverified"
    assert result.numeric_evidence == {}


@pytest.mark.parametrize("value", [None, True, 1.2, "NaN", "Infinity", "missing"])
def test_invalid_financial_values_are_rejected(value):
    with pytest.raises(ProbeError):
        decimal_value(value)


def test_high_precision_decimal():
    assert decimal_value("0.123456789012345678901") == Decimal("0.123456789012345678901")
