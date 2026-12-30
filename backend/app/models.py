"""Evidence states: successful requests do not prove asset coverage or reconciliation."""

from dataclasses import dataclass, field
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from typing import Any


class ProbeError(RuntimeError):
    def __init__(
        self,
        code: str,
        *,
        retry_after: int | None = None,
        diagnostics: dict[str, str] | None = None,
    ):
        super().__init__(code)
        self.code = code
        self.retry_after = retry_after
        self.diagnostics = diagnostics or {}


def decimal_value(value: Any) -> Decimal:
    if isinstance(value, (bool, float)) or value is None:
        raise ProbeError("invalid_numeric_field")
    try:
        number = Decimal(value)
    except (InvalidOperation, TypeError, ValueError):
        raise ProbeError("invalid_numeric_field") from None
    if not number.is_finite():
        raise ProbeError("invalid_numeric_field")
    return number


def utc_now() -> str:
    return datetime.now(UTC).isoformat()


@dataclass(frozen=True)
class PermissionDecision:
    status: str  # read_only, unsafe, unknown
    reason: str

    @property
    def allowed(self) -> bool:
        return self.status in {"read_only", "read_only_queries"}


@dataclass
class EndpointResult:
    name: str
    path: str
    status: str
    reason: str | None = None
    record_count: int | None = None
    numeric_evidence: dict[str, str] = field(default_factory=dict)
    pagination: str = "not_applicable"
    requested_at: str | None = None
    observed_at: str | None = None
    docs: str = ""
    scope: str = ""
    diagnostics: dict[str, str] = field(default_factory=dict)
    holdings: list[dict[str, str | None]] = field(default_factory=list)
    positions: list[dict[str, str | None]] = field(default_factory=list)


@dataclass
class AccountResult:
    account_id: str
    exchange: str
    configured_mode: str
    status: str = "not_probed"
    permissions: str = "not_checked"
    mode_verified: bool = False
    coverage_verified: bool = False
    reconciled: bool = False
    endpoints: list[EndpointResult] = field(default_factory=list)
    blockers: list[str] = field(default_factory=list)


@dataclass
class RunReport:
    run_id: str
    started_at: str
    live: bool
    accounts: list[AccountResult]
    schema_version: int = 2
    finished_at: str | None = None
    gate_one: str = "pending_user_confirmation"
    notes: list[str] = field(
        default_factory=lambda: [
            "No portfolio total is computed in phase 0.",
            "Amounts and balances are private local data; do not publish this report.",
            "A successful endpoint response does not prove account mode or anchor coverage.",
            "Manual product inventory and exchange UI comparison remain required.",
        ]
    )
