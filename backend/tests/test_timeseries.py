"""Synthetic offline tests for incremental snapshot timeseries integrity."""

import json
from decimal import Decimal
from pathlib import Path

from app.config import load_config
from app.dashboard import _summarize_run_account
from app.models import AccountResult, EndpointResult, RunReport
from app.report import write_report
from app.timeseries import CACHE_FILENAME, load_portfolio_timeseries


def _accounts():
    return load_config(Path(__file__).resolve().parents[2] / "accounts.example.yaml").accounts


def _wallet_report(run_id: str, stamp: str, account_id: str, exchange: str, mode: str, bal: str):
    if exchange == "binance":
        ep = EndpointResult(
            "wallet_overview",
            "/sapi/v1/asset/wallet/balance",
            "responded",
            numeric_evidence={"wallet.spot.usdtBalance": bal},
        )
    elif exchange == "gate":
        ep = EndpointResult(
            "wallet_total",
            "/api/v4/wallet/total_balance",
            "responded",
            numeric_evidence={"walletTotal.usdtBalance": bal},
        )
    else:
        ep = EndpointResult(
            "funding_wallet",
            "/v5/asset/transfer/query-account-coins-balance",
            "responded",
            holdings=[
                {
                    "asset": "USDT",
                    "field": "walletBalance",
                    "amount": bal,
                    "source": "/v5/asset/transfer/query-account-coins-balance",
                    "source_record": "balance.0",
                }
            ],
        )
    return RunReport(
        run_id,
        stamp,
        True,
        [AccountResult(account_id, exchange, mode, "probed", endpoints=[ep])],
        finished_at=stamp,
    )


def test_timeseries_carry_forward_and_failure_clears_stale_balance(tmp_path: Path):
    accs = tuple(a for a in _accounts() if a.id in {"binance", "gate"})
    # Run 1: binance=100, gate=50 (full coverage 2/2)
    write_report(
        _wallet_report("r1", "2026-12-20T00:00:00+00:00", "binance", "binance", "unified", "100"),
        tmp_path,
    )
    write_report(
        _wallet_report("r2", "2026-12-20T01:00:00+00:00", "gate", "gate", "unified", "50"),
        tmp_path,
    )
    # Run 3: binance=120 (carry forward gate=50 -> 170, cov 2/2, delta=+20)
    write_report(
        _wallet_report("r3", "2026-12-20T02:00:00+00:00", "binance", "binance", "unified", "120"),
        tmp_path,
    )
    # Run 4: gate becomes blocked -> NEVER retain stale gate=50! Total becomes 120, cov 1/2.
    write_report(
        RunReport(
            "r4",
            "2026-12-20T03:00:00+00:00",
            True,
            [
                AccountResult(
                    "gate", "gate", "unified", "blocked", blockers=["authentication_failed"]
                )
            ],
            finished_at="2026-12-20T03:00:00+00:00",
        ),
        tmp_path,
    )
    # Offline plan report must be ignored.
    write_report(
        RunReport(
            "r5",
            "2026-12-20T04:00:00+00:00",
            False,
            [AccountResult("gate", "gate", "unified", "not_probed")],
            finished_at="2026-12-20T04:00:00+00:00",
        ),
        tmp_path,
    )

    ts = load_portfolio_timeseries(tmp_path, accs, _summarize_run_account)
    all_pts = ts["all"]["points"]
    assert [p["v"] for p in all_pts] == ["100.00", "150.00", "170.00", "120.00"]
    assert [p["cov"] for p in all_pts] == [1, 2, 2, 1]
    assert all_pts[-1]["partial"] is True
    # Earliest point with cov==1 is 100.00; latest with cov==1 is 120.00 -> delta +20.00 (+20.00%)
    assert ts["all"]["comparable"] is True
    assert ts["all"]["delta_usdt"] == "20.00"
    assert ts["all"]["delta_pct"] == "20.00"

    cache_path = tmp_path / CACHE_FILENAME
    assert cache_path.is_file()
    assert cache_path.stat().st_mode & 0o777 == 0o600
    # Re-reading from corrupted cache rebuilds cleanly.
    cache_path.write_text("{bad json", encoding="utf-8")
    ts2 = load_portfolio_timeseries(tmp_path, accs, _summarize_run_account)
    assert ts2["all"]["points"] == all_pts


def test_timeseries_excludes_stale_peers_older_than_24h(tmp_path: Path):
    accs = tuple(a for a in _accounts() if a.id in {"binance", "gate"})
    write_report(
        _wallet_report("old", "2026-12-01T00:00:00+00:00", "binance", "binance", "unified", "100"),
        tmp_path,
    )
    write_report(
        _wallet_report("new", "2026-12-03T00:00:00+00:00", "gate", "gate", "unified", "40"),
        tmp_path,
    )
    ts = load_portfolio_timeseries(tmp_path, accs, _summarize_run_account)
    pts = ts["all"]["points"]
    assert len(pts) == 2
    assert pts[1]["v"] == "40.00"
    assert pts[1]["cov"] == 1
    assert pts[1]["partial"] is True


def test_timeseries_no_fake_delta_when_only_one_point_matches_coverage(tmp_path: Path):
    accs = tuple(a for a in _accounts() if a.id in {"binance", "gate"})
    write_report(
        _wallet_report("p1", "2026-12-20T00:00:00+00:00", "binance", "binance", "unified", "100"),
        tmp_path,
    )
    write_report(
        _wallet_report("p2", "2026-12-20T01:00:00+00:00", "gate", "gate", "unified", "50"),
        tmp_path,
    )
    ts = load_portfolio_timeseries(tmp_path, accs, _summarize_run_account)
    assert ts["all"]["comparable"] is False
    assert ts["all"]["delta_usdt"] is None
    assert Decimal(ts["all"]["points"][-1]["v"]) == Decimal("150.00")
    # Ensure cached JSON contains no raw endpoint fields.
    raw_cache = (tmp_path / CACHE_FILENAME).read_text(encoding="utf-8")
    assert "wallet.spot.usdtBalance" not in json.dumps(json.loads(raw_cache))


def test_timeseries_excludes_ibkr_from_crypto_coverage_denominator(tmp_path: Path):
    from app.config import Account

    accs = tuple(a for a in _accounts() if a.id in {"binance", "gate"}) + (
        Account(
            id="ibkr",
            exchange="ibkr",
            label="IBKR",
            mode="flex",
            key_ref="keychain:exchange-dashboard/ibkr",
        ),
    )
    write_report(
        _wallet_report("c1", "2026-12-20T00:00:00+00:00", "binance", "binance", "unified", "100"),
        tmp_path,
    )
    write_report(
        _wallet_report("c2", "2026-12-20T01:00:00+00:00", "gate", "gate", "unified", "50"),
        tmp_path,
    )
    ts = load_portfolio_timeseries(tmp_path, accs, _summarize_run_account)
    last = ts["all"]["points"][-1]
    assert last["cov"] == 2
    assert last["total"] == 2
    assert last["partial"] is False
