"""Synthetic tests for official documented permission schemas, not real API replays."""

from dataclasses import replace

import pytest
from app.catalog import ENDPOINTS, for_account
from app.permissions import evaluate_permissions
from app.transport import HOSTS
from probes.runner import endpoint_evidence


@pytest.mark.parametrize(
    "permission_type,status",
    [
        ("readonly", "read_only"),
        ("read_and_write", "unsafe"),
        ("read-only", "unknown"),
        (None, "unknown"),
    ],
)
def test_bitget_uta_global_flag(permission_type, status):
    result = evaluate_permissions(
        "bitget", {"permType": permission_type, "permissions": ["uta_trade"]}, mode="unified"
    )
    assert result.status == status


@pytest.mark.parametrize(
    "code", ["coow", "cpow", "stow", "smow", "ttow", "wtow", "wwow", "chow", "p2p", "pllw", "taxw"]
)
def test_bitget_classic_write_codes_are_blocked(code):
    assert (
        evaluate_permissions("bitget", {"authorities": ["stor", code]}, mode="classic").status
        == "unsafe"
    )


def test_bitget_classic_read_codes_leave_earn_proof_incomplete():
    result = evaluate_permissions(
        "bitget", {"authorities": ["stor", "coor", "wtor", "pllr"]}, mode="classic"
    )
    assert result.status == "unknown"
    assert result.reason == "classic_earn_write_permissions_unverifiable"


def test_bitget_unknown_authority_not_assumed_readonly():
    assert (
        evaluate_permissions(
            "bitget", {"authorities": ["future-capability"]}, mode="classic"
        ).status
        == "unknown"
    )


def gate_key(**extra):
    return {
        "key": "synthetic-current-key",
        "state": 1,
        "perms": [{"name": "spot", "read_only": True}, {"name": "account", "read_only": True}],
        **extra,
    }


def test_gate_matches_current_key_not_a_different_readonly_key():
    payload = [gate_key(key="other-key"), gate_key(perms=[{"name": "wallet", "read_only": False}])]
    assert evaluate_permissions("gate", payload, api_key="synthetic-current-key").status == "unsafe"


def test_gate_all_permissions_explicitly_readonly():
    assert evaluate_permissions("gate", [gate_key()], api_key="synthetic-current-key").allowed


@pytest.mark.parametrize(
    "payload",
    [
        [],
        [gate_key(key={"mode": 2})],
        [gate_key(), gate_key()],
        [gate_key(perms=[])],
        [gate_key(perms=[{"name": "spot"}])],
        [gate_key(state=True)],
    ],
)
def test_gate_ambiguous_schema_never_passes(payload):
    assert (
        evaluate_permissions("gate", payload, api_key="synthetic-current-key").status == "unknown"
    )


@pytest.mark.parametrize(
    "change", [{"isMaster": False}, {"parentUid": "123"}, {"uta": 0}, {"uta": True}]
)
def test_bybit_subaccount_or_unverified_mode_blocks_assets(change):
    payload = {
        "readOnly": 1,
        "permissions": {"Earn": ["Earn"]},
        "isMaster": True,
        "parentUid": "0",
        "uta": 1,
        **change,
    }
    assert not evaluate_permissions("bybit", payload, mode="unified").allowed


def test_bybit_trade_labels_do_not_override_global_readonly():
    payload = {
        "readOnly": 1,
        "permissions": {"ContractTrade": ["Order", "Position"], "Earn": ["Earn"]},
        "isMaster": True,
        "parentUid": "0",
        "uta": 1,
    }
    assert evaluate_permissions("bybit", payload, mode="unified").allowed


def test_actual_catalog_only_contains_fixed_documented_hosts(account):
    assert len(ENDPOINTS) >= 20
    for endpoint in ENDPOINTS:
        assert endpoint.host in HOSTS[endpoint.exchange]
        assert endpoint.docs.startswith("https://")
        assert endpoint.path.startswith("/")
        assert all(
            fragment not in endpoint.path.lower()
            for fragment in (
                "/create",
                "/cancel",
                "/withdraw",
                "/subscribe",
                "/redeem",
            )
        )
        if "/transfer" in endpoint.path.lower():
            assert endpoint.path == "/v5/asset/transfer/query-account-coins-balance"
    assert len([item for item in for_account(account) if item.kind == "permissions"]) == 1


def test_verified_gate_positions_and_bitget_earn_overview_route():
    gate_positions = [
        item for item in ENDPOINTS if item.exchange == "gate" and item.kind == "positions"
    ]
    assert {item.path for item in gate_positions} == {
        "/api/v4/futures/usdt/positions",
    }
    uta_earn = {
        item.path
        for item in ENDPOINTS
        if item.exchange == "bitget" and "unified" in item.modes and item.kind == "earn"
    }
    assert uta_earn == {
        "/api/v3/earn/savings/assets",
        "/api/v3/earn/elite-assets",
    }


def test_nested_bybit_equity_and_missing_equity(account):
    endpoint = next(item for item in for_account(account) if item.kind == "anchor")
    result = endpoint_evidence(endpoint, {"list": [{"totalEquity": "123.456"}]})
    assert result.numeric_evidence == {"list.0.totalEquity": "123.456"}
    assert endpoint_evidence(endpoint, {"list": []}).status == "scope_unverified"


def test_unknown_earn_shape_is_not_success(account):
    endpoint = next(item for item in for_account(account) if item.kind == "earn")
    assert endpoint_evidence(endpoint, {"unexpected": []}).status == "schema_unknown"


def test_only_allowlisted_binance_funding_post_is_permitted(account):
    from app.catalog import Endpoint, require_catalogued
    from app.models import ProbeError

    binance = replace(account, exchange="binance", mode="unified")
    funding_ep = next(e for e in for_account(binance) if e.name == "funding_assets")
    assert funding_ep.method == "POST"
    require_catalogued(binance, funding_ep)

    bad_post = Endpoint(
        "bad",
        "binance",
        ("unified",),
        "balances",
        "api.binance.com",
        "/api/v3/order",
        docs="https://developers.binance.com/",
        method="POST",
    )
    with pytest.raises(ProbeError):
        require_catalogued(binance, bad_post)


def test_binance_earn_rows_are_counted_without_raw_identity(account):
    selected = replace(account, exchange="binance")
    endpoint = next(item for item in for_account(selected) if item.kind == "earn")
    result = endpoint_evidence(endpoint, {"rows": [{"uid": "private-id"}], "total": 1})
    assert result.record_count == 1
    assert "private-id" not in repr(result)
    assert result.pagination == "first_page_only_coverage_unverified"
