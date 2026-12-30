"""One-shot phase-0 probing: permissions first, no asset totals, no retry storm."""

import re
import time
import uuid
from collections.abc import Callable
from decimal import Decimal
from typing import Any

from app.catalog import Endpoint, for_account
from app.config import Account
from app.holdings import normalize_holdings, normalize_positions, normalized_anchor_evidence
from app.models import AccountResult, EndpointResult, ProbeError, RunReport, decimal_value, utc_now
from app.permissions import evaluate_permissions
from app.secrets import CredentialError, CredentialStore
from app.transport import SignedTransport


def endpoint_evidence(endpoint: Endpoint, payload: Any) -> EndpointResult:
    result = EndpointResult(endpoint.name, endpoint.path, "responded", observed_at=utc_now())
    if not isinstance(payload, (dict, list)):
        result.status = "schema_unknown"
        result.reason = "expected_object_or_list"
        return result
    if isinstance(payload, list):
        result.record_count = len(payload)
    elif endpoint.exchange == "ibkr" and endpoint.name == "flex_statement":
        pos_list = payload.get("open_positions", [])
        cash_list = payload.get("cash_report", [])
        result.record_count = (len(pos_list) if isinstance(pos_list, list) else 0) + (
            len(cash_list) if isinstance(cash_list, list) else 0
        )
    else:
        for list_name in (
            "list",
            "assets",
            "balances",
            "rows",
            "resultList",
            "userAssets",
            "balance",
        ):
            if isinstance(payload.get(list_name), list):
                result.record_count = len(payload[list_name])
                break
        if result.record_count is None and isinstance(payload.get("details"), dict):
            result.record_count = len(payload["details"])
    if endpoint.kind in {"balances", "positions", "earn"} and result.record_count is None:
        result.status = "schema_unknown"
        result.reason = "documented_record_list_missing"
    for name in endpoint.numeric_fields:
        value: Any = payload
        for part in name.split("."):
            if isinstance(value, dict):
                value = value.get(part)
            elif isinstance(value, list) and part.isdigit() and int(part) < len(value):
                value = value[int(part)]
            else:
                value = None
                break
        if value is not None:
            try:
                result.numeric_evidence[name] = str(decimal_value(value))
            except ProbeError:
                result.status = "schema_unknown"
                result.reason = "invalid_documented_numeric_field"
    if endpoint.kind == "prices":
        symbol_field, separator = "symbol", ""
        change_field, change_mult = "", Decimal("1")
        if endpoint.exchange == "binance" and isinstance(payload, list):
            records, price_field = payload, "lastPrice"
            change_field, change_mult = "priceChangePercent", Decimal("1")
            pattern = r"[A-Z0-9]{1,24}(?:USDT|USDC|ETH|SOL|BTC|BNB)"
        elif (
            endpoint.exchange == "bybit"
            and isinstance(payload, dict)
            and payload.get("category") == "spot"
            and isinstance(payload.get("list"), list)
        ):
            records, price_field = payload["list"], "lastPrice"
            change_field, change_mult = "price24hPcnt", Decimal("100")
            pattern = r"[A-Z0-9]{1,24}USDT"
        elif endpoint.exchange == "bitget" and isinstance(payload, list):
            records, price_field = payload, "lastPr"
            change_field, change_mult = "change24h", Decimal("100")
            pattern = r"[A-Z0-9]{1,24}(?:USDT|USDC|BTC|ETH)"
        elif endpoint.exchange == "gate" and isinstance(payload, list):
            records, price_field = payload, "last"
            change_field, change_mult = "change_percentage", Decimal("1")
            symbol_field, separator = "currency_pair", "_"
            pattern = r"[A-Z0-9]{1,24}_(?:USDT|USDC|BTC|ETH)"
        else:
            result.status, result.reason = "schema_unknown", "spot_price_schema_unknown"
            return result
        seen, duplicate = set(), set()
        for item in records:
            if not isinstance(item, dict):
                continue
            raw_symbol = item.get(symbol_field)
            if not isinstance(raw_symbol, str) or not re.fullmatch(pattern, raw_symbol):
                continue
            symbol = raw_symbol.replace(separator, "") if separator else raw_symbol
            if symbol in seen:
                duplicate.add(symbol)
            seen.add(symbol)
            raw_price = (
                item.get("lastPrice")
                if endpoint.exchange == "binance" and "lastPrice" in item
                else item.get("price")
                if endpoint.exchange == "binance"
                else item.get(price_field)
            )
            try:
                price = decimal_value(raw_price)
                if price > 0:
                    result.numeric_evidence[f"{symbol}.lastPrice"] = str(price)
            except ProbeError:
                continue
            raw_change = item.get(change_field) if change_field else None
            if raw_change is not None and raw_change != "":
                try:
                    pct = decimal_value(raw_change) * change_mult
                    if Decimal("-100") <= pct <= Decimal("100000"):
                        text = format(pct, "f")
                        if "." in text:
                            text = text.rstrip("0").rstrip(".")
                        result.numeric_evidence[f"{symbol}.change24hPct"] = (
                            "0" if text in {"", "-0"} else text
                        )
                except ProbeError:
                    pass
        for symbol in duplicate:
            result.numeric_evidence.pop(f"{symbol}.lastPrice", None)
            result.numeric_evidence.pop(f"{symbol}.change24hPct", None)
    result.holdings = normalize_holdings(endpoint, payload)
    result.positions = normalize_positions(endpoint, payload)
    result.numeric_evidence.update(normalized_anchor_evidence(endpoint, payload))
    if endpoint.kind == "anchor" and not result.numeric_evidence:
        result.status = "scope_unverified"
        result.reason = "no_single_verified_usd_equity_field"
    if endpoint.paginated:
        # A first page, even an empty one, cannot prove complete product coverage.
        result.pagination = "first_page_only_coverage_unverified"
    return result


class ProbeRunner:
    def __init__(
        self,
        store: CredentialStore,
        transport_factory: Callable[..., SignedTransport] = SignedTransport,
        sleeper: Callable[[float], None] = time.sleep,
        allow_unverified_earn_readonly: bool = False,
        allow_write_key_readonly: bool = False,
    ):
        self.store = store
        self.transport_factory = transport_factory
        self.sleeper = sleeper
        self.allow_unverified_earn_readonly = allow_unverified_earn_readonly
        self.allow_write_key_readonly = allow_write_key_readonly

    def run(self, accounts: tuple[Account, ...], *, live: bool) -> RunReport:
        report = RunReport(uuid.uuid4().hex, utc_now(), live, [])
        for account in accounts:
            account_result = self._account(account, live=live)
            lookup = {item.name: item for item in for_account(account)}
            for item in account_result.endpoints:
                metadata = lookup.get(item.name)
                if metadata is not None:
                    item.docs, item.scope = metadata.docs, metadata.scope
            report.accounts.append(account_result)
        report.finished_at = utc_now()
        return report

    def _account(self, account: Account, *, live: bool) -> AccountResult:
        result = AccountResult(account.id, account.exchange, account.mode)
        endpoints = for_account(account)
        permission_endpoints = [item for item in endpoints if item.kind == "permissions"]
        if not live:
            result.blockers = [
                "live_probe_not_requested",
                "credentials_not_checked",
                "manual_ui_comparison_required",
            ]
            result.endpoints = [
                EndpointResult(item.name, item.path, "planned_not_called") for item in endpoints
            ]
            if not permission_endpoints:
                result.blockers.append("documented_permission_endpoint_unavailable")
            return result
        if len(permission_endpoints) != 1:
            result.status = "blocked"
            result.permissions = "unknown"
            result.blockers = ["documented_permission_endpoint_unavailable"]
            return result
        try:
            credentials = self.store.get(account)
        except CredentialError as exc:
            result.status = "blocked"
            result.blockers = [str(exc)]
            return result
        transport = self.transport_factory(account, credentials)
        try:
            permission_endpoint = permission_endpoints[0]
            requested_at = utc_now()
            try:
                evidence = transport.get(permission_endpoint)
                decision = evaluate_permissions(
                    account.exchange,
                    evidence,
                    mode=account.mode,
                    api_key=credentials.api_key,
                    allow_unverified_earn_readonly=self.allow_unverified_earn_readonly,
                    allow_write_key_readonly=self.allow_write_key_readonly,
                )
                result.permissions = decision.status
                result.endpoints.append(
                    EndpointResult(
                        permission_endpoint.name,
                        permission_endpoint.path,
                        "verified" if decision.allowed else "blocked",
                        reason=decision.reason,
                        requested_at=requested_at,
                        observed_at=utc_now(),
                    )
                )
                if not decision.allowed:
                    result.status = "blocked"
                    result.blockers = [decision.reason]
                    return result
                if decision.status == "read_only_queries":
                    result.blockers.append(decision.reason)
                transport.permissions_verified = True
            except ProbeError as exc:
                result.status = "blocked"
                result.permissions = "unknown"
                result.blockers = [exc.code]
                result.endpoints.append(
                    EndpointResult(
                        permission_endpoint.name,
                        permission_endpoint.path,
                        "failed",
                        reason=exc.code,
                        requested_at=requested_at,
                        diagnostics=exc.diagnostics,
                    )
                )
                return result
            terminal_error: str | None = None
            denied_hosts: dict[str, str] = {}
            for endpoint in endpoints:
                if endpoint.kind == "permissions":
                    continue
                skip_reason = terminal_error or (
                    denied_hosts.get(endpoint.host) if endpoint.kind != "prices" else None
                )
                if skip_reason:
                    result.endpoints.append(
                        EndpointResult(
                            endpoint.name,
                            endpoint.path,
                            "skipped",
                            reason=skip_reason,
                        )
                    )
                    continue
                # Serial, low-budget probe; no automatic retries or concurrent requests.
                self.sleeper(1.0)
                requested_at = utc_now()
                try:
                    item = endpoint_evidence(endpoint, transport.get(endpoint))
                    item.requested_at = requested_at
                    result.endpoints.append(item)
                except ProbeError as exc:
                    result.endpoints.append(
                        EndpointResult(
                            endpoint.name,
                            endpoint.path,
                            "failed",
                            reason=exc.code,
                            requested_at=requested_at,
                            diagnostics=exc.diagnostics,
                        )
                    )
                    if exc.code == "rate_limited":
                        terminal_error = exc.code
                    elif exc.code == "authentication_failed":
                        # A PM-domain denial does not negate verified read access on spot/SAPI.
                        denied_hosts[endpoint.host] = exc.code
            bad = {"failed", "skipped", "schema_unknown"}
            result.status = (
                "partial" if any(item.status in bad for item in result.endpoints) else "probed"
            )
            if account.exchange == "ibkr":
                result.blockers += ["manual_ui_comparison_required"]
            else:
                result.blockers += [
                    "account_mode_requires_confirmation",
                    "anchor_scope_requires_confirmation",
                    "manual_product_inventory_required",
                    "manual_ui_comparison_required",
                ]
            if account.exchange == "bybit":
                result.blockers.append("funding_wallet_coverage_unverified")
            if account.exchange == "gate":
                result.blockers.append("futures_endpoint_coverage_unverified")
            if account.exchange == "bitget" and account.mode == "unified":
                result.blockers.append("uta_earn_endpoint_compatibility_unverified")
            return result
        finally:
            transport.close()
