"""Incremental local snapshot timeseries built strictly from live report.json files."""

import json
import os
from collections.abc import Callable
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from app.config import Account
from app.models import ProbeError, decimal_value

TOKYO = ZoneInfo("Asia/Tokyo")
CACHE_FILENAME = ".timeseries_cache.json"
CACHE_VERSION = 2
FRESHNESS_SECONDS = 86400
MAX_WINDOW_POINTS = 120


def _parse_dec(raw: object) -> Decimal | None:
    if raw is None or isinstance(raw, (bool, float)):
        return None
    try:
        return decimal_value(str(raw))
    except ProbeError:
        return None


def _fmt_money(val: Decimal) -> str:
    return str(val.quantize(Decimal("0.01")))


def _load_cache(path: Path) -> dict[str, dict]:
    if path.is_symlink() or not path.is_file():
        return {}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
        if (
            not isinstance(payload, dict)
            or payload.get("version") != CACHE_VERSION
            or not isinstance(payload.get("runs"), dict)
        ):
            return {}
        return payload["runs"]
    except (OSError, ValueError, TypeError):
        return {}


def _write_cache(path: Path, runs: dict[str, dict]) -> None:
    if path.is_symlink():
        raise ValueError("Timeseries cache path must not be a symbolic link")
    content = json.dumps({"version": CACHE_VERSION, "runs": runs}, ensure_ascii=False)
    with NamedTemporaryFile(
        mode="w", encoding="utf-8", dir=path.parent, prefix=".ts_cache_", delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)
        try:
            os.chmod(tmp_path, 0o600)
            tmp.write(content)
            tmp.close()
            os.replace(tmp_path, path)
        finally:
            tmp_path.unlink(missing_ok=True)


def _downsample(points: list[dict], bucket_sec: int) -> list[dict]:
    if len(points) <= MAX_WINDOW_POINTS or bucket_sec <= 0:
        return points
    buckets: dict[int, dict] = {}
    for pt in points:
        buckets[pt["ts"] // bucket_sec] = pt
    sampled = [buckets[k] for k in sorted(buckets)]
    if sampled[0]["ts"] != points[0]["ts"]:
        sampled.insert(0, points[0])
    if sampled[-1]["ts"] != points[-1]["ts"]:
        sampled.append(points[-1])
    return sampled


def _window_payload(points: list[dict], cutoff_ts: int, bucket_sec: int) -> dict:
    if not points:
        return {
            "points": [],
            "comparable": False,
            "delta_usdt": None,
            "delta_pct": None,
            "start_label": None,
            "end_label": None,
            "partial_any": False,
        }
    window = [pt for pt in points if pt["ts"] >= cutoff_ts] if cutoff_ts > 0 else list(points)
    if not window:
        window = [points[-1]]
    last = window[-1]
    same_cov = [pt for pt in window if pt["cov"] == last["cov"]]
    comparable = False
    delta_usdt: str | None = None
    delta_pct: str | None = None
    if len(same_cov) >= 2:
        base_val = Decimal(same_cov[0]["v"])
        end_val = Decimal(last["v"])
        if base_val > 0:
            diff = end_val - base_val
            pct = diff / base_val * Decimal("100")
            comparable = True
            delta_usdt = _fmt_money(diff)
            delta_pct = _fmt_money(pct)
    sampled = _downsample(window, bucket_sec)
    return {
        "points": sampled,
        "comparable": comparable,
        "delta_usdt": delta_usdt,
        "delta_pct": delta_pct,
        "start_label": sampled[0]["t"],
        "end_label": sampled[-1]["t"],
        "partial_any": any(pt["partial"] for pt in sampled),
    }


def _extract_price_book(row: dict) -> dict[str, Decimal]:
    book: dict[str, Decimal] = {}
    for ep in row.get("endpoints", []):
        if ep.get("name") != "spot_prices" or ep.get("status") != "responded":
            continue
        for field, raw in ep.get("numeric_evidence", {}).items():
            if field.endswith(".lastPrice"):
                val = _parse_dec(raw)
                if val is not None and val > 0:
                    book[field[: -len(".lastPrice")]] = val
    return book


def load_portfolio_timeseries(
    root: Path,
    accounts: tuple[Account, ...],
    summarize_run_account: Callable[
        [Account, dict, dict[str, dict[str, Decimal]]],
        tuple[Decimal | None, Decimal | None, bool],
    ],
) -> dict:
    """Build honest As-Of snapshot timeseries across all live reports in ``root``.

    Newer blocked/failed attempts immediately clear an account's carried value so
    stale balances are never kept alive past a failure. Missing peers older than
    24h are excluded rather than treated as zero.
    """
    cache_path = root / CACHE_FILENAME
    runs_cache = _load_cache(cache_path)
    selected_map = {a.id: a for a in accounts}
    selected_keys = {(a.id, a.exchange, a.mode) for a in accounts}
    cache_dirty = False

    # First pass: collect run timestamps so spot price books can be carried forward
    # chronologically when evaluating uncached runs.
    raw_paths: list[Path] = []
    if root.is_dir() and not root.is_symlink():
        for path in sorted(root.glob("*/report.json")):
            if path.is_symlink() or path.parent.is_symlink():
                continue
            raw_paths.append(path)

    # Identify uncached live reports (and validate cached structure).
    run_records: list[tuple[datetime, str, dict]] = []
    uncached: list[tuple[datetime, str, dict]] = []
    for path in raw_paths:
        run_id = path.parent.name
        cached = runs_cache.get(run_id)
        if (
            isinstance(cached, dict)
            and cached.get("live") is False
            and isinstance(cached.get("started_at"), str)
        ):
            continue
        if (
            isinstance(cached, dict)
            and cached.get("live") is True
            and isinstance(cached.get("started_at"), str)
            and isinstance(cached.get("accounts"), dict)
        ):
            try:
                started = datetime.fromisoformat(cached["started_at"])
                if started.utcoffset() is None:
                    raise ValueError("naive timestamp")
                run_records.append((started, run_id, cached))
                continue
            except ValueError:
                pass
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(report, dict):
                continue
            started = datetime.fromisoformat(report["started_at"])
            finished = datetime.fromisoformat(report["finished_at"])
            if started.utcoffset() is None or finished.utcoffset() is None or finished < started:
                continue
            if report.get("live") is False:
                runs_cache[run_id] = {"live": False, "started_at": report["started_at"]}
                cache_dirty = True
                continue
            if report.get("live") is not True or report.get("schema_version") not in {1, 2}:
                continue
            if not isinstance(report.get("accounts"), list):
                continue
            uncached.append((started, run_id, report))
        except (OSError, ValueError, KeyError, TypeError):
            continue

    # Merge cached exchange spot price books chronologically to price uncached runs
    # that lack their own spot_prices endpoint (e.g., partial Earn-only runs).
    price_state: dict[str, dict[str, Decimal]] = {}
    all_work = sorted(
        [(ts, rid, "cached", obj) for ts, rid, obj in run_records]
        + [(ts, rid, "raw", obj) for ts, rid, obj in uncached],
        key=lambda item: item[0],
    )

    ordered_entries: list[tuple[datetime, dict[str, dict]]] = []
    for started, run_id, kind, obj in all_work:
        if kind == "cached":
            ordered_entries.append((started, obj["accounts"]))
            continue

        # Update price_state from raw report before summarizing this run's accounts.
        for row in obj["accounts"]:
            if not isinstance(row, dict):
                continue
            ex = row.get("exchange")
            if isinstance(ex, str):
                book = _extract_price_book(row)
                if book:
                    price_state[ex] = {**price_state.get(ex, {}), **book}

        acct_summaries: dict[str, dict] = {}
        for row in obj["accounts"]:
            if not isinstance(row, dict):
                continue
            aid = row.get("account_id")
            ex = row.get("exchange")
            mode = row.get("configured_mode")
            status = row.get("status")
            if (
                not isinstance(aid, str)
                or not isinstance(ex, str)
                or not isinstance(mode, str)
                or status not in {"blocked", "probed", "partial"}
                or not isinstance(row.get("endpoints"), list)
                or not isinstance(row.get("blockers"), list)
            ):
                continue
            acc_obj = selected_map.get(aid)
            if acc_obj is None or (aid, ex, mode) not in selected_keys:
                continue
            if status == "blocked":
                acct_summaries[aid] = {
                    "exchange": ex,
                    "mode": mode,
                    "status": status,
                    "read": False,
                    "usdt": None,
                    "usd": None,
                }
                continue
            usdt_total, usd_anchor, has_read = summarize_run_account(acc_obj, row, price_state)
            acct_summaries[aid] = {
                "exchange": ex,
                "mode": mode,
                "status": status,
                "read": has_read,
                "usdt": _fmt_money(usdt_total) if usdt_total is not None else None,
                "usd": _fmt_money(usd_anchor) if usd_anchor is not None else None,
            }

        runs_cache[run_id] = {
            "live": True,
            "started_at": obj["started_at"],
            "accounts": acct_summaries,
        }
        cache_dirty = True
        ordered_entries.append((started, acct_summaries))

    if cache_dirty and root.is_dir() and not root.is_symlink():
        try:
            _write_cache(cache_path, runs_cache)
        except OSError:
            pass

    # Build As-Of carry-forward timeline over crypto (non-brokerage) accounts only.
    crypto_accounts = [a for a in accounts if a.exchange != "ibkr"] or list(accounts)
    crypto_ids = {a.id for a in crypto_accounts}
    total_accounts = len(crypto_accounts)
    as_of: dict[str, dict] = {}
    points: list[dict] = []
    for started, acct_map in ordered_entries:
        touched_selected = False
        for aid, info in acct_map.items():
            if aid not in crypto_ids:
                continue
            acc = selected_map.get(aid)
            if acc is None:
                continue
            if info.get("exchange") != acc.exchange or info.get("mode") != acc.mode:
                continue
            touched_selected = True
            # Always overwrite: a newer failure/blocked/None immediately clears old balance!
            if info.get("status") == "blocked" or not info.get("read"):
                as_of[aid] = {"ts": started, "usdt": None, "usd": None}
            else:
                as_of[aid] = {
                    "ts": started,
                    "usdt": _parse_dec(info.get("usdt")),
                    "usd": _parse_dec(info.get("usd")),
                }
        if not touched_selected:
            continue
        usdt_sum = Decimal(0)
        usd_sum = Decimal(0)
        cov = 0
        for state in as_of.values():
            if state["usdt"] is None:
                continue
            age = (started - state["ts"]).total_seconds()
            if age <= FRESHNESS_SECONDS:
                usdt_sum += state["usdt"]
                if state["usd"] is not None:
                    usd_sum += state["usd"]
                cov += 1
        if cov == 0:
            continue
        ts_int = int(started.timestamp())
        pt = {
            "ts": ts_int,
            "t": started.astimezone(TOKYO).strftime("%m-%d %H:%M"),
            "v": _fmt_money(usdt_sum),
            "usd": _fmt_money(usd_sum),
            "cov": cov,
            "total": total_accounts,
            "partial": cov < total_accounts,
        }
        # Merge runs starting within the same second so only the settled state shows.
        if points and points[-1]["ts"] == ts_int:
            points[-1] = pt
        else:
            points.append(pt)

    last_ts = points[-1]["ts"] if points else 0
    return {
        "total_runs": len(points),
        "24h": _window_payload(points, last_ts - 86400, 0),
        "7d": _window_payload(points, last_ts - 7 * 86400, 3600),
        "30d": _window_payload(points, last_ts - 30 * 86400, 6 * 3600),
        "all": _window_payload(points, 0, 86400),
    }
