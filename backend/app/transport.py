"""Strict GET-only signed requests; no redirects, proxies, retries or raw error logging."""

import base64
import hashlib
import hmac
import json
import re
import time
import xml.etree.ElementTree as ET
from collections.abc import Callable
from decimal import Decimal
from urllib.parse import urlencode

import httpx

from app.catalog import Endpoint, require_catalogued
from app.config import Account
from app.models import ProbeError
from app.secrets import Credentials

HOSTS = {
    "binance": {"api.binance.com", "papi.binance.com", "fapi.binance.com", "dapi.binance.com"},
    "bitget": {"api.bitget.com"},
    "bybit": {"api.bybit.com"},
    "gate": {"api.gateio.ws"},
    "ibkr": {"ndcdyn.interactivebrokers.com"},
}


def _safe_xml_root(raw: bytes) -> ET.Element:
    if len(raw) > 8 * 1024 * 1024:
        raise ProbeError("response_too_large")
    upper = raw[:4096].upper()
    if b"<!DOCTYPE" in upper or b"<!ENTITY" in upper:
        raise ProbeError("unsafe_xml_response")
    try:
        return ET.fromstring(raw)  # noqa: S314 -- DOCTYPE/ENTITY explicitly rejected above
    except ET.ParseError:
        raise ProbeError("invalid_xml_response") from None


def _parse_ibkr_statement_xml(root: ET.Element) -> dict:
    """Whitelist strictly non-PII financial attributes from IBKR FlexQueryResponse XML."""
    base_ccy = "USD"
    report_date = ""
    acct_info = root.find(".//AccountInformation")
    if acct_info is not None:
        raw_ccy = acct_info.attrib.get("currency", "")
        if re.fullmatch(r"[A-Z]{3,5}", raw_ccy):
            base_ccy = raw_ccy
    stmt = root.find(".//FlexStatement")
    if stmt is not None:
        raw_to = stmt.attrib.get("toDate", "")
        if re.fullmatch(r"[0-9-]{8,10}", raw_to):
            report_date = raw_to

    equity_summary: list[dict[str, str]] = []
    for tag in ("EquitySummaryByReportDateInBase", "EquitySummaryInBase"):
        for node in root.findall(f".//{tag}"):
            row = {
                k: node.attrib[k]
                for k in ("reportDate", "currency", "total", "cash", "stock", "options", "bonds")
                if k in node.attrib
            }
            if row:
                equity_summary.append(row)
                if "currency" in row and re.fullmatch(r"[A-Z]{3,5}", row["currency"]):
                    base_ccy = row["currency"]
                if "reportDate" in row and re.fullmatch(r"[0-9-]{8,10}", row["reportDate"]):
                    if row["reportDate"] >= report_date:
                        report_date = row["reportDate"]

    cash_report: list[dict[str, str]] = []
    for node in root.findall(".//CashReportCurrency"):
        row = {
            k: node.attrib[k]
            for k in ("currency", "endingCash", "endingSettledCash")
            if k in node.attrib
        }
        if row:
            cash_report.append(row)

    open_positions: list[dict[str, str]] = []
    for node in root.findall(".//OpenPosition"):
        row = {
            k: node.attrib[k]
            for k in (
                "symbol",
                "currency",
                "assetCategory",
                "position",
                "markPrice",
                "positionValue",
                "fifoPnlUnrealized",
                "fxRateToBase",
                "levelOfDetail",
            )
            if k in node.attrib
        }
        if row:
            open_positions.append(row)

    conversion_rates: list[dict[str, str]] = []
    for node in root.findall(".//ConversionRate"):
        row = {
            k: node.attrib[k] for k in ("fromCurrency", "toCurrency", "rate") if k in node.attrib
        }
        if row:
            conversion_rates.append(row)

    return {
        "base_currency": base_ccy,
        "report_date": report_date,
        "equity_summary": equity_summary,
        "cash_report": cash_report,
        "open_positions": open_positions,
        "conversion_rates": conversion_rates,
    }


class SignedTransport:
    def __init__(
        self,
        account: Account,
        credentials: Credentials,
        client: httpx.Client | None = None,
        clock: Callable[[], float] = time.time,
        sleeper: Callable[[float], None] = time.sleep,
    ):
        credentials.validate(account.exchange)
        self.account = account
        self.credentials = credentials
        self.clock = clock
        self.sleeper = sleeper
        self._owns_client = client is None
        self._ibkr_ref_code: str | None = None
        self.client = (
            client
            if client is not None
            else httpx.Client(
                timeout=httpx.Timeout(15, connect=10),
                follow_redirects=False,
                trust_env=False,
            )
        )
        self.permissions_verified = False

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def get(self, endpoint: Endpoint):
        require_catalogued(self.account, endpoint)
        if endpoint.kind != "permissions" and not self.permissions_verified:
            raise ProbeError("permissions_not_verified")
        if endpoint.host not in HOSTS[self.account.exchange]:
            raise ProbeError("host_not_allowlisted")
        if not endpoint.path.startswith("/") or any(
            part in endpoint.path for part in ("?", "#", "://", "..", "\\")
        ):
            raise ProbeError("invalid_endpoint_path")
        if self.account.exchange == "ibkr":
            return self._get_ibkr_flex(endpoint)
        headers, query = self._sign(endpoint)
        url = f"https://{endpoint.host}{endpoint.path}" + (f"?{query}" if query else "")
        try:
            if endpoint.method == "POST":
                response = self.client.post(url, headers=headers, follow_redirects=False)
            else:
                response = self.client.get(url, headers=headers, follow_redirects=False)
        except httpx.HTTPError:
            raise ProbeError("temporarily_unavailable") from None
        if response.status_code in {418, 429}:
            retry_after = response.headers.get("Retry-After", "")
            delay = min(int(retry_after), 300) if retry_after.isdigit() else None
            raise self._failure(response, "rate_limited", retry_after=delay)
        if response.status_code in {401, 403}:
            raise self._failure(response, "authentication_failed")
        if 300 <= response.status_code < 400:
            raise self._failure(response, "redirect_refused")
        if response.status_code >= 500:
            raise self._failure(response, "temporarily_unavailable")
        if response.status_code != 200:
            raise self._failure(response, "http_request_rejected")
        # Private payloads are consumed in memory only, never echoed or persisted.
        if len(response.content) > 8 * 1024 * 1024:
            raise ProbeError("response_too_large")
        try:
            payload = json.loads(response.content, parse_float=Decimal)
        except (ValueError, UnicodeError):
            raise ProbeError("invalid_json_response") from None
        if self.account.exchange == "bybit":
            if (
                not isinstance(payload, dict)
                or type(payload.get("retCode")) is not int
                or payload["retCode"] != 0
            ):
                raise self._failure(response, "exchange_request_rejected")
            if "result" not in payload:
                raise ProbeError("response_schema_unknown")
            return payload["result"]
        if self.account.exchange == "bitget":
            if not isinstance(payload, dict) or payload.get("code") != "00000":
                raise self._failure(response, "exchange_request_rejected")
            if "data" not in payload:
                raise ProbeError("response_schema_unknown")
            return payload["data"]
        if self.account.exchange == "binance" and isinstance(payload, dict) and "code" in payload:
            if type(payload["code"]) is not int or payload["code"] not in (0, 200):
                raise self._failure(response, "exchange_request_rejected")
        if self.account.exchange == "gate" and isinstance(payload, dict) and "label" in payload:
            raise self._failure(response, "exchange_request_rejected")
        return payload

    @staticmethod
    def _failure(
        response: httpx.Response,
        code: str,
        *,
        retry_after: int | None = None,
    ) -> ProbeError:
        # Only fixed fields and bounded numeric codes; never messages, headers, or payloads.
        diagnostics = {"http_status": str(response.status_code)}
        if len(response.content) <= 65536:
            try:
                payload = json.loads(response.content, parse_float=Decimal)
            except (ValueError, UnicodeError):
                payload = None
            if isinstance(payload, dict):
                for field_name in ("retCode", "code"):
                    value = payload.get(field_name)
                    if (type(value) is int or isinstance(value, str)) and re.fullmatch(
                        r"-?\d{1,12}",
                        str(value),
                        flags=re.ASCII,
                    ):
                        diagnostics["exchange_error_code"] = str(value)
                label = payload.get("label")
                if isinstance(label, str) and label in {
                    "INVALID_KEY",
                    "INVALID_SIGNATURE",
                    "IP_FORBIDDEN",
                    "REQUEST_EXPIRED",
                    "FORBIDDEN",
                    "UNAUTHORIZED",
                    "MISSING_REQUIRED_HEADER",
                }:
                    diagnostics["exchange_error_label"] = label
        return ProbeError(code, retry_after=retry_after, diagnostics=diagnostics)

    def _ibkr_get_xml(self, path: str, query_params: dict[str, str]) -> ET.Element:
        url = f"https://ndcdyn.interactivebrokers.com{path}?{urlencode(query_params)}"
        headers = {"Accept": "application/xml", "User-Agent": "Python/3.12"}
        try:
            response = self.client.get(url, headers=headers, follow_redirects=False)
        except httpx.HTTPError:
            raise ProbeError("temporarily_unavailable") from None
        if response.status_code in {418, 429}:
            retry_after = response.headers.get("Retry-After", "")
            delay = min(int(retry_after), 300) if retry_after.isdigit() else None
            raise ProbeError(
                "rate_limited",
                retry_after=delay,
                diagnostics={"http_status": str(response.status_code)},
            )
        if response.status_code in {401, 403}:
            raise ProbeError(
                "authentication_failed",
                diagnostics={"http_status": str(response.status_code)},
            )
        if 300 <= response.status_code < 400:
            raise ProbeError(
                "redirect_refused",
                diagnostics={"http_status": str(response.status_code)},
            )
        if response.status_code >= 500:
            raise ProbeError(
                "temporarily_unavailable",
                diagnostics={"http_status": str(response.status_code)},
            )
        if response.status_code != 200:
            raise ProbeError(
                "http_request_rejected",
                diagnostics={"http_status": str(response.status_code)},
            )
        return _safe_xml_root(response.content)

    def _get_ibkr_flex(self, endpoint: Endpoint) -> dict:
        if endpoint.name == "permissions":
            root = self._ibkr_get_xml(
                endpoint.path,
                {"t": self.credentials.api_key, "q": self.credentials.secret, "v": "3"},
            )
            status = (root.findtext("Status") or "").strip()
            ref_code = (root.findtext("ReferenceCode") or "").strip()
            if status != "Success" or not re.fullmatch(r"[A-Za-z0-9]{1,64}", ref_code):
                err_code = (root.findtext("ErrorCode") or "").strip()
                diags = {"exchange_error_code": err_code} if err_code.isdigit() else {}
                code = (
                    "authentication_failed"
                    if err_code in {"1012", "1015", "1016"}
                    else "exchange_request_rejected"
                )
                raise ProbeError(code, diagnostics=diags)
            self._ibkr_ref_code = ref_code
            return {"status": "Success", "has_reference_code": True}
        if endpoint.name == "flex_statement":
            if not self._ibkr_ref_code:
                raise ProbeError("permissions_not_verified")
            for attempt in range(4):
                root = self._ibkr_get_xml(
                    endpoint.path,
                    {"t": self.credentials.api_key, "q": self._ibkr_ref_code, "v": "3"},
                )
                if root.tag == "FlexQueryResponse":
                    return _parse_ibkr_statement_xml(root)
                err_code = (root.findtext("ErrorCode") or "").strip()
                if root.tag == "FlexStatementResponse" and err_code == "1019" and attempt < 3:
                    self.sleeper(3.0)
                    continue
                diags = {"exchange_error_code": err_code} if err_code.isdigit() else {}
                raise ProbeError("exchange_request_rejected", diagnostics=diags)
            raise ProbeError("temporarily_unavailable")
        raise ProbeError("endpoint_not_allowlisted")

    def _sign(self, endpoint: Endpoint) -> tuple[dict[str, str], str]:
        query = urlencode(endpoint.params)
        timestamp_ms = str(int(self.clock() * 1000))
        secret = self.credentials.secret.encode()
        headers = {"Accept": "application/json", "User-Agent": "exchange-readonly-probe/0.1"}
        if endpoint.kind == "prices":
            # Catalogued public market reads must not send credentials or signed parameters.
            return headers, query
        if self.account.exchange == "binance":
            params = (*endpoint.params, ("timestamp", timestamp_ms), ("recvWindow", "5000"))
            query = urlencode(params)
            signature = hmac.new(secret, query.encode(), hashlib.sha256).hexdigest()
            headers["X-MBX-APIKEY"] = self.credentials.api_key
            return headers, f"{query}&signature={signature}"
        if self.account.exchange == "bybit":
            recv_window = "5000"
            message = f"{timestamp_ms}{self.credentials.api_key}{recv_window}{query}"
            headers.update(
                {
                    "X-BAPI-API-KEY": self.credentials.api_key,
                    "X-BAPI-TIMESTAMP": timestamp_ms,
                    "X-BAPI-RECV-WINDOW": recv_window,
                    "X-BAPI-SIGN": hmac.new(secret, message.encode(), hashlib.sha256).hexdigest(),
                    "X-BAPI-SIGN-TYPE": "2",
                }
            )
        elif self.account.exchange == "bitget":
            path = endpoint.path + (f"?{query}" if query else "")
            digest = hmac.new(secret, f"{timestamp_ms}GET{path}".encode(), hashlib.sha256).digest()
            headers.update(
                {
                    "ACCESS-KEY": self.credentials.api_key,
                    "ACCESS-TIMESTAMP": timestamp_ms,
                    "ACCESS-PASSPHRASE": self.credentials.passphrase or "",
                    "ACCESS-SIGN": base64.b64encode(digest).decode(),
                }
            )
        elif self.account.exchange == "gate":
            timestamp = str(int(self.clock()))
            empty_hash = hashlib.sha512(b"").hexdigest()
            message = f"GET\n{endpoint.path}\n{query}\n{empty_hash}\n{timestamp}"
            headers.update(
                {
                    "KEY": self.credentials.api_key,
                    "Timestamp": timestamp,
                    "SIGN": hmac.new(secret, message.encode(), hashlib.sha512).hexdigest(),
                }
            )
        else:
            raise ProbeError("unsupported_exchange")
        return headers, query
