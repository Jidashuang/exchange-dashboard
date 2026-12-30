"""Local dashboard regression with synthetic reports."""

from dataclasses import replace
from pathlib import Path

from app.config import load_config
from app.dashboard import write_dashboard
from app.models import AccountResult, EndpointResult, RunReport
from app.report import write_report


def test_dashboard_uses_each_accounts_latest_live_attempt(tmp_path):
    config = load_config(Path(__file__).resolve().parents[2] / "accounts.example.yaml")
    configured = {item.id: item for item in config.accounts}
    bybit = replace(configured["bybit"], label="Bybit <main>")
    gate, binance = configured["gate"], configured["binance"]
    for day, live, result in (
        (4, False, AccountResult("gate", "gate", "unified")),
        (2, True, AccountResult("gate", "gate", "unified", "blocked")),
        (
            1,
            True,
            AccountResult(
                "bybit",
                "bybit",
                "unified",
                "probed",
                endpoints=[
                    EndpointResult(
                        "linear_usdt_positions",
                        "/position",
                        "responded",
                        record_count=0,
                        pagination="first_page_only_coverage_unverified",
                    ),
                ],
            ),
        ),
        (
            1,
            True,
            AccountResult(
                "gate",
                "gate",
                "unified",
                "probed",
                endpoints=[
                    EndpointResult(
                        "wallet", "/wallet", "responded", numeric_evidence={"total": "123.45"}
                    ),
                ],
            ),
        ),
    ):
        stamp = f"2026-12-{day:02}T10:00:00+00:00"
        write_report(
            RunReport(f"{day}-{result.account_id}", stamp, live, [result], finished_at=stamp),
            tmp_path,
        )

    path = write_dashboard((bybit, gate, binance), tmp_path)
    html = path.read_text()
    assert path.stat().st_mode & 0o777 == 0o600
    assert "Bybit &lt;main&gt;" in html
    assert "2026-12-01 19:00:00" in html
    assert "2026-12-02 19:00:00" in html
    assert "2026-12-04 19:00:00" not in html
    assert "返回 0 条记录 · 仅首批" in html
    assert "123.45" not in html
    assert "取数受阻" in html
    assert "暂无真实探测报告" in html
    assert write_dashboard((bybit,), tmp_path) == path
    assert "Gate" not in path.read_text()


def test_dashboard_csp_hash_dark_theme_and_zero_external_assets(tmp_path):
    import base64
    import hashlib
    import re

    config = load_config(Path(__file__).resolve().parents[2] / "accounts.example.yaml")
    path = write_dashboard(config.accounts, tmp_path)
    html = path.read_text(encoding="utf-8")
    assert path.stat().st_mode & 0o777 == 0o600
    assert 'data-theme="dark"' in html
    for ctrl in (
        'id="theme-toggle"',
        'id="privacy-toggle"',
        'id="hedge-netting"',
        'id="hide-dust"',
        'id="nw-svg"',
        'id="donut-svg"',
    ):
        assert ctrl in html
    scripts = re.findall(r"<script>(.*?)</script>", html, flags=re.S)
    assert len(scripts) == 1
    expected_hash = (
        "sha256-" + base64.b64encode(hashlib.sha256(scripts[0].encode()).digest()).decode()
    )
    assert f"script-src '{expected_hash}'" in html
    assert not re.search(r"<(?:script|link|img)[^>]+(?:src|href)=\"https?://", html)


def test_dust_threshold_config_validation(tmp_path):
    import pytest
    from app.config import ConfigError

    cfg_path = tmp_path / "accounts.yaml"
    base = (Path(__file__).resolve().parents[2] / "accounts.example.yaml").read_text()
    cfg_path.write_text(base)
    assert load_config(cfg_path).dust_threshold_usd.as_tuple().exponent <= 0
    cfg_path.write_text(base.replace('"0.11"', '"-1"'))
    with pytest.raises(ConfigError):
        load_config(cfg_path)
