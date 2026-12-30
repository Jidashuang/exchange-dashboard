"""Strict local configuration: identifiers and Keychain references, never secrets."""

import os
import re
from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Any

import yaml

MANUAL_HOLDINGS_FILENAME = "manual_holdings.yaml"


class ConfigError(ValueError):
    """Invalid or unsafe configuration; messages must not echo input values."""


class UniqueLoader(yaml.SafeLoader):
    """Reject duplicate keys instead of silently replacing account settings."""


def _mapping(loader: UniqueLoader, node: yaml.MappingNode) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=True)
        if not isinstance(key, str) or key in result:
            raise ConfigError("YAML keys must be unique strings")
        result[key] = loader.construct_object(value_node, deep=True)
    return result


UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)


@dataclass(frozen=True)
class ManualHolding:
    asset: str
    amount: Decimal
    label: str = "双币赢 / API 未开放理财"
    settles_at: str | None = None
    strike_price: Decimal | None = None
    source: str = "config"


def parse_manual_holdings(raw_manual: Any, *, source: str = "config") -> tuple[ManualHolding, ...]:
    if not isinstance(raw_manual, list):
        raise ConfigError("manual_holdings must be a list")
    allowed = {"asset", "amount", "label", "settles_at", "strike_price"}
    items: list[ManualHolding] = []
    for entry in raw_manual:
        if (
            not isinstance(entry, dict)
            or not {"asset", "amount"}.issubset(entry)
            or not set(entry).issubset(allowed)
        ):
            raise ConfigError("manual_holdings entries require asset and amount")
        m_asset = entry["asset"]
        if not isinstance(m_asset, str) or not re.fullmatch(r"[A-Za-z0-9._-]{1,24}", m_asset):
            raise ConfigError("manual_holdings asset must be a safe ticker symbol")
        raw_amt = entry["amount"]
        if isinstance(raw_amt, bool) or not isinstance(raw_amt, (str, int, Decimal)):
            raise ConfigError("manual_holdings amount must be a decimal string or integer")
        try:
            m_amount = Decimal(str(raw_amt))
        except (InvalidOperation, ValueError):
            raise ConfigError("manual_holdings amount must be a valid decimal") from None
        if not m_amount.is_finite() or m_amount <= 0:
            raise ConfigError("manual_holdings amount must be finite and positive")
        m_label = entry.get("label", "双币赢 / API 未开放理财")
        if (
            not isinstance(m_label, str)
            or not m_label
            or len(m_label) > 64
            or any(ord(char) < 32 for char in m_label)
        ):
            raise ConfigError("manual_holdings label must be printable and <= 64 characters")
        raw_settles = entry.get("settles_at")
        m_settles: str | None = None
        if raw_settles is not None and raw_settles != "":
            if not isinstance(raw_settles, str) or len(raw_settles) > 40:
                raise ConfigError("manual_holdings settles_at must be an ISO timestamp string")
            try:
                parsed_dt = datetime.fromisoformat(raw_settles)
            except ValueError:
                raise ConfigError("manual_holdings settles_at must be valid ISO-8601") from None
            if parsed_dt.utcoffset() is None:
                raise ConfigError("manual_holdings settles_at must include timezone offset")
            m_settles = parsed_dt.isoformat()
        raw_strike = entry.get("strike_price")
        m_strike: Decimal | None = None
        if raw_strike is not None and raw_strike != "":
            if isinstance(raw_strike, bool) or not isinstance(raw_strike, (str, int, Decimal)):
                raise ConfigError("manual_holdings strike_price must be a decimal")
            try:
                parsed_strike = Decimal(str(raw_strike))
            except (InvalidOperation, ValueError):
                raise ConfigError("manual_holdings strike_price must be a valid decimal") from None
            if not parsed_strike.is_finite() or parsed_strike <= 0:
                raise ConfigError("manual_holdings strike_price must be finite and positive")
            m_strike = parsed_strike
        items.append(
            ManualHolding(
                asset=m_asset,
                amount=m_amount,
                label=m_label,
                settles_at=m_settles,
                strike_price=m_strike,
                source=source,
            )
        )
    return tuple(items)


def load_manual_holdings_file(
    path: Path, valid_account_ids: set[str]
) -> dict[str, tuple[ManualHolding, ...]]:
    if path.is_symlink():
        raise ConfigError("manual_holdings file must not be a symbolic link")
    if not path.exists():
        return {}
    try:
        with path.open(encoding="utf-8") as stream:
            data = yaml.load(stream, Loader=UniqueLoader)  # noqa: S506
    except (OSError, yaml.YAMLError):
        raise ConfigError("Cannot read valid local manual_holdings YAML") from None
    if not isinstance(data, dict) or set(data) - {"holdings"}:
        raise ConfigError("manual_holdings YAML must contain only top-level holdings mapping")
    raw_map = data.get("holdings", {})
    if not isinstance(raw_map, dict):
        raise ConfigError("manual_holdings holdings field must be a mapping")
    result: dict[str, tuple[ManualHolding, ...]] = {}
    for acc_id, raw_list in raw_map.items():
        if not isinstance(acc_id, str) or acc_id not in valid_account_ids:
            raise ConfigError("manual_holdings references an unknown account ID")
        result[acc_id] = parse_manual_holdings(raw_list, source="overlay")
    return result


def save_manual_holdings_file(
    path: Path,
    holdings_by_account: dict[str, tuple[ManualHolding, ...]],
    valid_account_ids: set[str],
) -> None:
    if path.is_symlink():
        raise ConfigError("manual_holdings file must not be a symbolic link")
    serialized: dict[str, list[dict[str, str]]] = {}
    for acc_id, items in holdings_by_account.items():
        if acc_id not in valid_account_ids:
            raise ConfigError("manual_holdings references an unknown account ID")
        if not items:
            continue
        rows: list[dict[str, str]] = []
        for item in items:
            row: dict[str, str] = {
                "asset": item.asset,
                "amount": format(item.amount, "f"),
                "label": item.label,
            }
            if item.settles_at is not None:
                row["settles_at"] = item.settles_at
            if item.strike_price is not None:
                row["strike_price"] = format(item.strike_price, "f")
            rows.append(row)
        if rows:
            serialized[acc_id] = rows
    content = yaml.safe_dump({"holdings": serialized}, allow_unicode=True, sort_keys=True)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=".manual_", delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)
        try:
            os.chmod(tmp_path, 0o600)
            tmp.write(content)
            tmp.close()
            os.replace(tmp_path, path)
        finally:
            tmp_path.unlink(missing_ok=True)


@dataclass(frozen=True)
class Account:
    id: str
    exchange: str
    label: str
    mode: str
    key_ref: str
    manual_holdings: tuple[ManualHolding, ...] = ()

    @property
    def keychain_service(self) -> str:
        return self.key_ref.removeprefix("keychain:")


@dataclass(frozen=True)
class Config:
    accounts: tuple[Account, ...]
    tolerance: Decimal
    dust_threshold_usd: Decimal = Decimal("0.11")


def load_config(path: Path) -> Config:
    try:
        with path.open(encoding="utf-8") as stream:
            # UniqueLoader inherits SafeLoader; it only rejects duplicate mapping keys.
            data = yaml.load(stream, Loader=UniqueLoader)  # noqa: S506
    except (OSError, yaml.YAMLError):
        raise ConfigError("Cannot read valid local YAML configuration") from None
    if not isinstance(data, dict) or set(data) - {"accounts", "settings", "coverage"}:
        raise ConfigError("Configuration contains unsupported top-level fields")
    rows = data.get("accounts")
    if not isinstance(rows, list) or not rows:
        raise ConfigError("At least one account is required")
    accounts: list[Account] = []
    ids: set[str] = set()
    modes = {
        "binance": {"unified"},
        "bitget": {"classic", "unified"},
        "bybit": {"unified"},
        "gate": {"unified"},
        "ibkr": {"flex"},
    }
    required_keys = {"id", "exchange", "label", "mode", "key_ref"}
    allowed_keys = required_keys | {"manual_holdings"}
    for row in rows:
        if (
            not isinstance(row, dict)
            or not required_keys.issubset(row)
            or not set(row).issubset(allowed_keys)
        ):
            raise ConfigError(
                "Account fields must be id/exchange/label/mode/key_ref "
                "(plus optional manual_holdings)"
            )
        if not all(isinstance(row[k], str) for k in required_keys):
            raise ConfigError("Account fields must be strings")
        identifier = row["id"]
        if not re.fullmatch(r"[a-z][a-z0-9-]{0,63}", identifier) or identifier in ids:
            raise ConfigError("Account IDs must be unique safe identifiers")
        if row["exchange"] not in modes or row["mode"] not in modes[row["exchange"]]:
            raise ConfigError("Unsupported exchange or account mode")
        if row["key_ref"] != f"keychain:exchange-dashboard/{identifier}":
            raise ConfigError("Key reference must match this account's dedicated Keychain service")
        if (
            not row["label"]
            or len(row["label"]) > 64
            or any(ord(char) < 32 for char in row["label"])
        ):
            raise ConfigError("Account label must be printable and at most 64 characters")
        manual_items = parse_manual_holdings(row.get("manual_holdings", []), source="config")
        accounts.append(
            Account(
                id=row["id"],
                exchange=row["exchange"],
                label=row["label"],
                mode=row["mode"],
                key_ref=row["key_ref"],
                manual_holdings=manual_items,
            )
        )
        ids.add(identifier)
    settings = data.get("settings", {})
    if not isinstance(settings, dict) or set(settings) - {
        "timezone",
        "snapshot_time",
        "reconcile_tolerance",
        "dust_threshold_usd",
        "stablecoin_valuation",
    }:
        raise ConfigError("Unsupported settings")
    if settings.get("timezone", "Asia/Tokyo") != "Asia/Tokyo":
        raise ConfigError("Phase 0 reports use Asia/Tokyo")
    if settings.get("stablecoin_valuation", "market") != "market":
        raise ConfigError("Stablecoin valuation must use market prices")
    try:
        tolerance = Decimal(str(settings.get("reconcile_tolerance", "0.005")))
    except (InvalidOperation, ValueError):
        raise ConfigError("Reconciliation tolerance must be a decimal") from None
    if not tolerance.is_finite() or not Decimal("0") < tolerance <= Decimal("0.1"):
        raise ConfigError("Reconciliation tolerance must be > 0 and <= 0.1")
    try:
        dust_threshold = Decimal(str(settings.get("dust_threshold_usd", "0.11")))
    except (InvalidOperation, ValueError):
        raise ConfigError("Dust threshold must be a decimal") from None
    if isinstance(settings.get("dust_threshold_usd"), bool) or not (
        dust_threshold.is_finite() and dust_threshold >= 0
    ):
        raise ConfigError("Dust threshold must be a finite non-negative decimal")
    if not isinstance(data.get("coverage", {}), dict):
        raise ConfigError("Coverage must be a mapping; phase 0 does not infer coverage")
    overlay_path = path.parent / MANUAL_HOLDINGS_FILENAME
    if overlay_path.exists() or overlay_path.is_symlink():
        overlay = load_manual_holdings_file(overlay_path, ids)
        accounts = [
            Account(
                id=acc.id,
                exchange=acc.exchange,
                label=acc.label,
                mode=acc.mode,
                key_ref=acc.key_ref,
                manual_holdings=acc.manual_holdings + overlay.get(acc.id, ()),
            )
            for acc in accounts
        ]
    return Config(tuple(accounts), tolerance, dust_threshold)
