"""Fail-closed permission evaluation, including uncertain Earn write capabilities."""

import hmac
from typing import Any

from app.models import PermissionDecision


def _gate(payload: Any, api_key: str | None) -> PermissionDecision:
    if not isinstance(payload, list) or not isinstance(api_key, str) or not api_key:
        return PermissionDecision("unknown", "current_key_permissions_unverifiable")
    matching = [
        item
        for item in payload
        if isinstance(item, dict)
        and isinstance(item.get("key"), str)
        and hmac.compare_digest(item["key"], api_key)
    ]
    if len(matching) != 1:
        return PermissionDecision("unknown", "current_key_not_uniquely_identified")
    item = matching[0]
    if type(item.get("state")) is not int:
        return PermissionDecision("unknown", "key_state_schema_unknown")
    if item["state"] != 1:
        return PermissionDecision("unsafe", "key_not_active")
    permissions = item.get("perms")
    if not isinstance(permissions, list) or not permissions:
        return PermissionDecision("unknown", "permission_groups_missing")
    for permission in permissions:
        if (
            not isinstance(permission, dict)
            or not isinstance(permission.get("name"), str)
            or not permission["name"]
            or type(permission.get("read_only")) is not bool
        ):
            return PermissionDecision("unknown", "permission_schema_unknown")
        if permission["read_only"] is False:
            return PermissionDecision("unsafe", "key_allows_writes")
    return PermissionDecision("read_only", "current_key_all_groups_readonly")


def evaluate_permissions(
    exchange: str,
    payload: Any,
    *,
    mode: str | None = None,
    api_key: str | None = None,
    allow_unverified_earn_readonly: bool = False,
    allow_write_key_readonly: bool = False,
) -> PermissionDecision:
    if exchange == "gate":
        return _gate(payload, api_key)
    if exchange == "ibkr":
        if not isinstance(payload, dict):
            return PermissionDecision("unknown", "ibkr_flex_token_unverified")
        if payload.get("status") == "Success" and payload.get("has_reference_code") is True:
            return PermissionDecision("read_only", "ibkr_flex_readonly_token_verified")
        if payload.get("status") == "Fail":
            return PermissionDecision("unsafe", "ibkr_flex_request_rejected")
        return PermissionDecision("unknown", "ibkr_flex_token_unverified")
    if not isinstance(payload, dict):
        return PermissionDecision("unknown", "permission_schema_unknown")
    if exchange == "bybit":
        read_only = payload.get("readOnly")
        if type(read_only) is not int or read_only not in {0, 1}:
            return PermissionDecision("unknown", "readonly_flag_missing_or_invalid")
        if read_only == 0:
            return PermissionDecision("unsafe", "key_allows_writes")
        if not isinstance(payload.get("permissions"), dict):
            return PermissionDecision("unknown", "permission_groups_missing")
        if mode == "unified":
            if payload.get("isMaster") is not True or payload.get("parentUid") != "0":
                return PermissionDecision("unknown", "main_account_identity_unverified")
            if type(payload.get("uta")) is not int or payload["uta"] != 1:
                return PermissionDecision("unknown", "configured_account_mode_unverified")
        return PermissionDecision("read_only", "global_readonly_flag_verified")
    if exchange == "bitget" and mode == "unified":
        permission_type = payload.get("permType")
        permissions = payload.get("permissions")
        if permission_type == "read_and_write":
            if not allow_write_key_readonly:
                return PermissionDecision("unsafe", "key_allows_writes")
            if not isinstance(permissions, list) or not all(
                isinstance(item, str) for item in permissions
            ):
                return PermissionDecision("unknown", "permission_groups_missing")
            if "withdraw" in permissions:
                return PermissionDecision("unsafe", "key_allows_withdrawals")
            return PermissionDecision("read_only_queries", "write_capable_key_get_only")
        if permission_type != "readonly":
            return PermissionDecision("unknown", "global_readonly_flag_missing_or_invalid")
        if not isinstance(permissions, list):
            return PermissionDecision("unknown", "permission_groups_missing")
        return PermissionDecision("read_only", "global_readonly_flag_verified")
    if exchange == "bitget":
        read_codes = {
            "coor",
            "cpor",
            "stor",
            "smor",
            "ttor",
            "wtor",
            "taxr",
            "chor",
            "p2pr",
            "pllr",
        }
        write_codes = {
            "coow",
            "cpow",
            "stow",
            "smow",
            "ttow",
            "wtow",
            "wwow",
            "chow",
            "p2p",
            "pllw",
            "taxw",
        }
        authorities = payload.get("authorities")
        if not isinstance(authorities, list) or not all(
            isinstance(code, str) for code in authorities
        ):
            return PermissionDecision("unknown", "classic_authorities_schema_unknown")
        if any(code in write_codes for code in authorities):
            return PermissionDecision("unsafe", "key_allows_writes")
        if any(code not in read_codes for code in authorities):
            return PermissionDecision("unknown", "classic_authority_code_unknown")
        # Even all known read codes do not prove the absence of Earn-write capabilities.
        return PermissionDecision(
            "read_only_queries" if allow_unverified_earn_readonly and authorities else "unknown",
            "classic_earn_write_permissions_unverifiable",
        )
    if exchange == "binance":
        required = {
            "enableReading",
            "enableSpotAndMarginTrading",
            "enableFutures",
            "enableWithdrawals",
            "enableInternalTransfer",
            "permitsUniversalTransfer",
            "enableVanillaOptions",
        }
        if not required <= payload.keys() or any(
            type(payload[name]) is not bool for name in required
        ):
            return PermissionDecision("unknown", "permission_flags_missing_or_invalid")
        if not payload["enableReading"]:
            return PermissionDecision("unsafe", "reading_not_enabled")
        for name, value in payload.items():
            if name in {"enableReading", "ipRestrict"}:
                continue
            if (name.startswith("enable") or name.startswith("permits")) and value is not False:
                return PermissionDecision("unsafe", "write_or_unknown_capability_enabled")
        # Disabled spot/futures/withdrawal flags do not prove every Earn write is disabled.
        # In particular, the documentation leaves some USER_DATA capability gates unspecified.
        return PermissionDecision(
            "read_only_queries" if allow_unverified_earn_readonly else "unknown",
            "earn_write_permissions_unverifiable",
        )
    return PermissionDecision("unknown", "permission_verification_not_implemented")
