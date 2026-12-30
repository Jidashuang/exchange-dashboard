"""Public FX reference rates (ECB via Frankfurter + Kraken USDT/USD), zero secrets."""

import json
import os
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx

from app.models import ProbeError, decimal_value, utc_now

FX_FILENAME = ".fx_rates.json"
FX_SCHEMA_VERSION = 1
_FRANKFURTER_URL = "https://api.frankfurter.dev/v1/latest?base=USD&symbols=JPY,EUR,HKD"
_KRAKEN_USDT_URL = "https://api.kraken.com/0/public/Ticker?pair=USDTUSD"


def _pos_dec(raw: object) -> Decimal | None:
    if isinstance(raw, (bool, float)) or raw is None:
        return None
    try:
        val = decimal_value(str(raw))
    except ProbeError:
        return None
    return val if val > 0 else None


def fetch_public_fx_rates(client: httpx.Client | None = None) -> dict | None:
    """Fetch public ECB USD/JPY (and EUR/HKD) plus Kraken USDT/USD reference rates."""
    owns = client is None
    http = (
        client
        if client is not None
        else httpx.Client(
            timeout=httpx.Timeout(10, connect=8),
            follow_redirects=False,
            trust_env=False,
        )
    )
    rates: dict[str, str] = {}
    sources: dict[str, str] = {}
    fx_date: str | None = None
    try:
        try:
            resp = http.get(
                _FRANKFURTER_URL,
                headers={"Accept": "application/json", "User-Agent": "exchange-readonly-probe/0.1"},
                follow_redirects=False,
            )
            if resp.status_code == 200 and len(resp.content) <= 65536:
                data = json.loads(resp.content, parse_float=Decimal)
                if isinstance(data, dict) and isinstance(data.get("rates"), dict):
                    raw_date = data.get("date")
                    if isinstance(raw_date, str) and len(raw_date) == 10:
                        fx_date = raw_date
                    for sym in ("JPY", "EUR", "HKD"):
                        val = _pos_dec(data["rates"].get(sym))
                        if val is not None:
                            pair = f"USD{sym}"
                            rates[pair] = str(val)
                            sources[pair] = "ECB via Frankfurter"
        except (httpx.HTTPError, ValueError, TypeError):
            pass

        try:
            resp = http.get(
                _KRAKEN_USDT_URL,
                headers={"Accept": "application/json", "User-Agent": "exchange-readonly-probe/0.1"},
                follow_redirects=False,
            )
            if resp.status_code == 200 and len(resp.content) <= 65536:
                data = json.loads(resp.content, parse_float=Decimal)
                if (
                    isinstance(data, dict)
                    and data.get("error") == []
                    and isinstance(data.get("result"), dict)
                    and data["result"]
                ):
                    ticker = next(iter(data["result"].values()))
                    if isinstance(ticker, dict) and isinstance(ticker.get("c"), list):
                        val = _pos_dec(ticker["c"][0]) if ticker["c"] else None
                        if val is not None and Decimal("0.8") <= val <= Decimal("1.2"):
                            rates["USDTUSD"] = str(val)
                            sources["USDTUSD"] = "Kraken public spot"
        except (httpx.HTTPError, ValueError, TypeError):
            pass
    finally:
        if owns:
            http.close()

    if not rates:
        return None
    return {
        "version": FX_SCHEMA_VERSION,
        "fetched_at": utc_now(),
        "fx_date": fx_date,
        "rates": rates,
        "sources": sources,
    }


def write_fx_rates(root: Path, payload: dict) -> Path:
    if root.is_symlink():
        raise ValueError("Report root must not be a symbolic link")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / FX_FILENAME
    if path.is_symlink():
        raise ValueError("FX rates file must not be a symbolic link")
    content = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=root, prefix=".fx_", delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)
        try:
            os.chmod(tmp_path, 0o600)
            tmp.write(content)
            tmp.close()
            os.replace(tmp_path, path)
        finally:
            tmp_path.unlink(missing_ok=True)
    return path


def load_fx_rates(root: Path) -> dict | None:
    path = root / FX_FILENAME
    if path.is_symlink() or not path.is_file():
        return None
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(payload, dict)
            or payload.get("version") != FX_SCHEMA_VERSION
            or not isinstance(payload.get("rates"), dict)
        ):
            return None
        clean_rates: dict[str, str] = {}
        for pair, raw in payload["rates"].items():
            if not isinstance(pair, str) or len(pair) > 12:
                continue
            val = _pos_dec(raw)
            if val is not None:
                clean_rates[pair] = str(val)
        if not clean_rates:
            return None
        return {
            "version": FX_SCHEMA_VERSION,
            "fetched_at": payload.get("fetched_at")
            if isinstance(payload.get("fetched_at"), str)
            else None,
            "fx_date": payload.get("fx_date") if isinstance(payload.get("fx_date"), str) else None,
            "rates": clean_rates,
            "sources": payload.get("sources") if isinstance(payload.get("sources"), dict) else {},
        }
    except (OSError, ValueError, TypeError):
        return None
