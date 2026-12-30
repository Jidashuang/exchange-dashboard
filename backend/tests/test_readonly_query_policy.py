"""Explicit limited GET policy is not a blanket permission bypass."""

import pytest
from app.permissions import evaluate_permissions


def flags():
    return {
        "enableReading": True,
        "enableSpotAndMarginTrading": False,
        "enableFutures": False,
        "enableWithdrawals": False,
        "enableInternalTransfer": False,
        "permitsUniversalTransfer": False,
        "enableVanillaOptions": False,
    }


def test_limited_policy_is_explicit_and_retains_uncertainty():
    assert not evaluate_permissions("binance", flags()).allowed
    decision = evaluate_permissions("binance", flags(), allow_unverified_earn_readonly=True)
    assert decision.allowed
    assert decision.status == "read_only_queries"
    assert decision.reason == "earn_write_permissions_unverifiable"


def test_classic_read_codes_allow_only_explicit_get_policy():
    payload = {"authorities": ["stor"]}
    assert not evaluate_permissions("bitget", payload, mode="classic").allowed
    assert (
        evaluate_permissions(
            "bitget", payload, mode="classic", allow_unverified_earn_readonly=True
        ).status
        == "read_only_queries"
    )


@pytest.mark.parametrize(
    "payload", [{}, {"authorities": []}, {"authorities": ["new"]}, {"authorities": ["stow"]}]
)
def test_classic_policy_cannot_override_unknown_or_write_codes(payload):
    assert not evaluate_permissions(
        "bitget", payload, mode="classic", allow_unverified_earn_readonly=True
    ).allowed


@pytest.mark.parametrize(
    "field",
    [
        "enableSpotAndMarginTrading",
        "enableFutures",
        "enableWithdrawals",
        "enableInternalTransfer",
        "permitsUniversalTransfer",
        "enableNewWriteFeature",
    ],
)
def test_policy_never_overrides_enabled_write_capability(field):
    payload = flags()
    payload[field] = True
    assert not evaluate_permissions("binance", payload, allow_unverified_earn_readonly=True).allowed


def test_policy_never_overrides_unknown_schema_or_unified_writes():
    payload = flags()
    del payload["enableWithdrawals"]
    assert not evaluate_permissions("binance", payload, allow_unverified_earn_readonly=True).allowed
    assert not evaluate_permissions(
        "bitget",
        {"permType": "read_and_write"},
        mode="unified",
        allow_unverified_earn_readonly=True,
    ).allowed
