"""Loopback-only server for dashboard.html with 1-click refresh and optional auto-refresh."""

import argparse
import json
import subprocess
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    default_cfg = root / "accounts.yaml"
    if not default_cfg.exists():
        default_cfg = root / "accounts.example.yaml"

    parser = argparse.ArgumentParser(
        description="Serve local exchange portfolio dashboard with live refresh on 127.0.0.1 only."
    )
    parser.add_argument("--port", type=int, default=63329)
    parser.add_argument("--config", type=Path, default=default_cfg)
    parser.add_argument(
        "--auto-refresh",
        type=int,
        default=0,
        help="Auto-refresh interval in seconds (0 = manual only; minimum 60s when enabled).",
    )
    args = parser.parse_args()
    auto_sec = max(args.auto_refresh, 60) if args.auto_refresh > 0 else 0
    config_path = args.config.resolve()
    dashboard = root / "reports" / "dashboard.html"

    sys.path.insert(0, str(root / "backend"))
    from app.config import (
        MANUAL_HOLDINGS_FILENAME,
        ConfigError,
        load_config,
        load_manual_holdings_file,
        parse_manual_holdings,
        save_manual_holdings_file,
    )
    from app.dashboard import (
        load_latest,
        manual_holding_pricing_map,
        manual_holding_state,
        write_dashboard,
    )

    manual_path = config_path.parent / MANUAL_HOLDINGS_FILENAME
    allowed_hosts = {f"127.0.0.1:{args.port}", f"localhost:{args.port}"}
    allowed_origins = {f"http://127.0.0.1:{args.port}", f"http://localhost:{args.port}"}

    def current_account_ids() -> list[str]:
        return [acc.id for acc in load_config(config_path).accounts]

    state_lock = threading.Lock()
    state: dict[str, object] = {
        "refreshing": False,
        "last_error": None,
        "refresh_started_at": None,
    }

    def run_refresh() -> None:
        try:
            account_ids = current_account_ids()
            print(f"[refresh] started for {len(account_ids)} accounts", flush=True)
            probe_cmd = [
                sys.executable,
                "-m",
                "probes.cli",
                "probe",
                "--config",
                str(config_path),
                "--live",
                "--allow-unverified-earn-readonly",
                "--allow-write-key-readonly",
            ]
            for acc_id in account_ids:
                probe_cmd.extend(["--account", acc_id])
            probe_res = subprocess.run(  # noqa: S603
                probe_cmd,
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=240,
                check=False,
            )
            print(f"[refresh] probe exit={probe_res.returncode}", flush=True)
            if probe_res.returncode not in {0, 3, 4}:
                with state_lock:
                    state["last_error"] = f"probe_exit_{probe_res.returncode}"
                return
            dash_cmd = [
                sys.executable,
                "-m",
                "probes.cli",
                "dashboard",
                "--config",
                str(config_path),
            ]
            dash_res = subprocess.run(  # noqa: S603
                dash_cmd,
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=60,
                check=False,
            )
            print(f"[refresh] dashboard exit={dash_res.returncode}", flush=True)
            with state_lock:
                state["last_error"] = (
                    None if dash_res.returncode == 0 else f"dashboard_exit_{dash_res.returncode}"
                )
        except subprocess.TimeoutExpired:
            print("[refresh] timed out", flush=True)
            with state_lock:
                state["last_error"] = "refresh_timeout"
        except Exception as exc:
            print(f"[refresh] failed: {type(exc).__name__}", flush=True)
            with state_lock:
                state["last_error"] = "refresh_failed"
        finally:
            with state_lock:
                state["refreshing"] = False
                state["refresh_started_at"] = None

    def trigger_refresh() -> bool:
        with state_lock:
            if state["refreshing"]:
                return False
            state["refreshing"] = True
            state["last_error"] = None
            state["refresh_started_at"] = time.monotonic()
        threading.Thread(target=run_refresh, daemon=True).start()
        return True

    if auto_sec > 0:

        def scheduler() -> None:
            while True:
                time.sleep(auto_sec)
                trigger_refresh()

        threading.Thread(target=scheduler, daemon=True).start()

    class Preview(BaseHTTPRequestHandler):
        def _send_json(self, code: int, payload: dict[str, object]) -> None:
            body = json.dumps(payload).encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self) -> None:
            if self.path in {"/", "/index.html"}:
                self.send_response(302)
                self.send_header("Location", "/dashboard")
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                return
            if self.path == "/dashboard":
                if not dashboard.exists():
                    self.send_error(404)
                    return
                body = dashboard.read_bytes()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Cache-Control", "no-store")
                self.send_header("X-Content-Type-Options", "nosniff")
                self.end_headers()
                self.wfile.write(body)
                return
            if self.path == "/api/status":
                mtime = dashboard.stat().st_mtime if dashboard.exists() else 0.0
                with state_lock:
                    started = state["refresh_started_at"]
                    elapsed = (
                        int(time.monotonic() - started)
                        if isinstance(started, (int, float)) and state["refreshing"]
                        else 0
                    )
                    payload = {
                        "refreshing": bool(state["refreshing"]),
                        "last_mtime": mtime,
                        "auto_refresh_sec": auto_sec,
                        "last_error": state["last_error"],
                        "elapsed_sec": elapsed,
                        "account_count": len(current_account_ids()),
                    }
                self._send_json(200, payload)
                return
            if self.path == "/api/manual-holdings":
                try:
                    cfg = load_config(config_path)
                    valid_ids = {a.id for a in cfg.accounts}
                    overlay = load_manual_holdings_file(manual_path, valid_ids)
                    latest, _ = load_latest(root / "reports", cfg.accounts)
                    pricing = manual_holding_pricing_map(cfg.accounts, latest)
                except ConfigError as exc:
                    self._send_json(400, {"error": str(exc)})
                    return

                def ser_item(aid, item):
                    st, note = manual_holding_state(item)
                    unit_p = pricing.get((aid, item.asset.upper())) if st == "active" else None
                    return {
                        "asset": item.asset,
                        "amount": format(item.amount, "f"),
                        "label": item.label,
                        "settles_at": item.settles_at,
                        "strike_price": format(item.strike_price, "f")
                        if item.strike_price is not None
                        else None,
                        "expired": st == "expired",
                        "status_note": note,
                        "priced": bool(unit_p is not None) if st == "active" else None,
                        "unit_price": format(unit_p, "f") if unit_p is not None else None,
                    }

                inline_map = {
                    a.id: [ser_item(a.id, m) for m in a.manual_holdings if m.source == "config"]
                    for a in cfg.accounts
                    if any(m.source == "config" for m in a.manual_holdings)
                }
                overlay_map = {
                    aid: [ser_item(aid, m) for m in items] for aid, items in overlay.items()
                }
                self._send_json(
                    200,
                    {
                        "accounts": [{"id": a.id, "label": a.label} for a in cfg.accounts],
                        "inline": inline_map,
                        "overlay": overlay_map,
                    },
                )
                return
            self.send_error(404)

        def do_POST(self) -> None:
            if self.path == "/api/manual-holdings":
                host = self.headers.get("Host", "")
                origin = self.headers.get("Origin")
                if host not in allowed_hosts or (origin and origin not in allowed_origins):
                    self._send_json(403, {"error": "loopback_origin_required"})
                    return
                ctype = self.headers.get("Content-Type", "")
                if not ctype.startswith("application/json"):
                    self._send_json(400, {"error": "json_content_type_required"})
                    return
                raw_len = self.headers.get("Content-Length", "0")
                if not raw_len.isdigit() or int(raw_len) > 65536:
                    self._send_json(400, {"error": "invalid_payload_size"})
                    return
                body = self.rfile.read(int(raw_len))
                try:
                    data = json.loads(body.decode("utf-8"))
                    if not isinstance(data, dict) or not isinstance(data.get("holdings"), dict):
                        raise ConfigError("holdings mapping required")
                    cfg = load_config(config_path)
                    valid_ids = {a.id for a in cfg.accounts}
                    parsed = {}
                    total_saved = 0
                    for aid, raw_list in data["holdings"].items():
                        if not isinstance(aid, str) or aid not in valid_ids:
                            raise ConfigError("unknown account ID")
                        clean_rows = []
                        if not isinstance(raw_list, list):
                            raise ConfigError("account holdings must be a list")
                        for entry in raw_list:
                            if not isinstance(entry, dict):
                                raise ConfigError("holding entry must be an object")
                            clean_rows.append(
                                {
                                    k: entry[k]
                                    for k in (
                                        "asset",
                                        "amount",
                                        "label",
                                        "settles_at",
                                        "strike_price",
                                    )
                                    if k in entry
                                }
                            )
                        items = parse_manual_holdings(clean_rows, source="overlay")
                        if items:
                            parsed[aid] = items
                            total_saved += len(items)
                    with state_lock:
                        save_manual_holdings_file(manual_path, parsed, valid_ids)
                        refreshed_cfg = load_config(config_path)
                        write_dashboard(
                            refreshed_cfg.accounts,
                            root / "reports",
                            dust_threshold=refreshed_cfg.dust_threshold_usd,
                        )
                    print(f"[manual] saved {total_saved} items", flush=True)
                except (ValueError, UnicodeError, ConfigError) as exc:
                    self._send_json(400, {"error": str(exc)})
                    return
                except OSError:
                    self._send_json(500, {"error": "save_failed"})
                    return
                self._send_json(200, {"ok": True, "saved": total_saved})
                return
            if self.path != "/api/refresh":
                self.send_error(404)
                return
            started = trigger_refresh()
            self._send_json(202, {"status": "started" if started else "already_running"})

        def log_message(self, fmt: str, *args) -> None:
            # Do not print browser-supplied paths or request headers.
            return

    server = ThreadingHTTPServer(("127.0.0.1", args.port), Preview)
    mode_note = f" (auto-refresh every {auto_sec}s)" if auto_sec else " (manual refresh)"
    print(f"http://127.0.0.1:{args.port}/dashboard{mode_note}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
