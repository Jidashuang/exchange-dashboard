"""Offline tests for the 100% synthetic showcase demo generator."""

from datetime import UTC, datetime
from pathlib import Path

import pytest
from app.demo import render_demo_portfolio, write_demo_dashboard
from app.secrets import MacOSKeychain
from probes.cli import main


def test_render_demo_portfolio_contains_synthetic_showcase_features():
    now = datetime(2026, 12, 30, 7, 30, tzinfo=UTC)
    html = render_demo_portfolio(now=now)
    # Crypto total: 28450 + 9820 + 7650 + 6840 + 5660 = 58420.00
    assert "≈ 58,420.00" in html
    assert "$24,500.00 USD" in html
    assert "$125.00 USD" in html
    assert "手动补录已到期停计提醒" in html
    assert "rGOOGL" in html
    assert "rNVDA" in html
    assert "BTCUSDT" in html
    assert 'data-ccy="usd" type="button"' in html
    assert 'data-ccy="usd" type="button" disabled' not in html
    assert "Content-Security-Policy" in html
    assert "sha256-" in html


def test_cli_demo_runs_offline_without_config_or_keychain(tmp_path: Path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(MacOSKeychain, "get", lambda *args: pytest.fail("keychain forbidden"))
    out_file = tmp_path / "showcase" / "demo.html"
    assert main(["demo", "--output", str(out_file)]) == 0
    assert out_file.is_file()
    out_text = capsys.readouterr().out
    assert "100% synthetic data" in out_text
    assert "≈ 58,420.00" in out_file.read_text(encoding="utf-8")


def test_write_demo_dashboard_rejects_symlink(tmp_path: Path):
    real = tmp_path / "real.html"
    real.write_text("old", encoding="utf-8")
    link = tmp_path / "link.html"
    link.symlink_to(real)
    with pytest.raises(ValueError, match="symbolic link"):
        write_demo_dashboard(link)
    assert real.read_text(encoding="utf-8") == "old"
