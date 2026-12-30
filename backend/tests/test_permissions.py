import pytest
from app.permissions import evaluate_permissions


@pytest.mark.parametrize(
    "value,status",
    [(1, "read_only"), (0, "unsafe"), (True, "unknown"), ("1", "unknown"), (None, "unknown")],
)
def test_bybit_global_readonly_flag_is_strict(value, status):
    assert evaluate_permissions("bybit", {"readOnly": value, "permissions": {}}).status == status


def test_bybit_requires_permission_groups():
    assert not evaluate_permissions("bybit", {"readOnly": 1}).allowed


def binance_flags():
    return {
        "enableReading": True,
        "enableSpotAndMarginTrading": False,
        "enableFutures": False,
        "enableWithdrawals": False,
        "enableInternalTransfer": False,
        "permitsUniversalTransfer": False,
        "enableVanillaOptions": False,
    }


def test_binance_flags_do_not_prove_all_earn_writes_disabled():
    result = evaluate_permissions("binance", binance_flags())
    assert result.status == "unknown"
    assert result.reason == "earn_write_permissions_unverifiable"


@pytest.mark.parametrize(
    "field",
    [
        "enableSpotAndMarginTrading",
        "enableFutures",
        "enableWithdrawals",
        "enableInternalTransfer",
        "permitsUniversalTransfer",
        "enableVanillaOptions",
        "enableNewWriteFeature",
    ],
)
def test_binance_write_and_future_capabilities_are_refused(field):
    payload = binance_flags()
    payload[field] = True
    assert evaluate_permissions("binance", payload).status == "unsafe"


def test_binance_missing_flag_is_unknown():
    payload = binance_flags()
    del payload["enableWithdrawals"]
    assert evaluate_permissions("binance", payload).status == "unknown"


@pytest.mark.parametrize(
    "exchange,payload", [("bitget", {}), ("gate", {}), ("bybit", []), ("binance", None)]
)
def test_unknown_schema_never_passes(exchange, payload):
    assert not evaluate_permissions(exchange, payload).allowed
