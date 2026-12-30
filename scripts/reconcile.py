"""Compare dashboard totals with numbers read by hand from each exchange's web UI.

Offline only: no network, no Keychain. Exit 0 = every account passes,
1 = at least one mismatch or stale pair, 2 = incomplete or invalid input.
"""

import csv
import sys
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path

ACCOUNTS = ("binance", "bitget-1", "bitget-2", "bybit", "gate")
FIELDS = ("account", "web_total", "web_time", "dashboard_total", "dashboard_time", "unit", "note")
TOLERANCE = Decimal("0.005")  # Same as settings.reconcile_tolerance.
MAX_GAP_MINUTES = 10


def check(row: dict[str, str]) -> tuple[str, str]:
    values = {key: (row.get(key) or "").strip() for key in FIELDS}
    if not all(values[key] for key in FIELDS[1:6]):
        return "TODO", "未核对：网页或看板数字、时间、单位没填全"
    try:
        web = Decimal(values["web_total"].replace(",", ""))
        shown = Decimal(values["dashboard_total"].replace(",", ""))
        web_at = datetime.fromisoformat(values["web_time"])
        shown_at = datetime.fromisoformat(values["dashboard_time"])
        gap = abs((web_at - shown_at).total_seconds()) / 60
    except (InvalidOperation, TypeError, ValueError):
        return "TODO", "格式错误：金额要是数字，时间要像 2026-12-25 13:00"
    if not (web.is_finite() and shown.is_finite()) or web < 0 or shown < 0:
        return "TODO", "格式错误：金额必须是非负数"
    if gap > MAX_GAP_MINUTES:
        return "FAIL", f"两个数字相隔 {gap:.0f} 分钟，超过 {MAX_GAP_MINUTES} 分钟，需重读"
    diff = shown - web
    ratio = abs(diff) / web if web else (Decimal(0) if not shown else Decimal(1))
    detail = f"差额 {diff:+} {values['unit']}（{ratio * 100:.2f}%）"
    return ("PASS" if ratio <= TOLERANCE else "FAIL"), detail


def main(argv: list[str]) -> int:
    if len(argv) != 2:
        print("用法：python3 scripts/reconcile.py reports/reconcile-YYYY-MM-DD.csv")
        return 2
    path = Path(argv[1])
    if not path.is_file():
        print(f"找不到文件：{path}")
        return 2
    with path.open(encoding="utf-8-sig", newline="") as handle:
        rows = [row for row in csv.DictReader(handle) if (row.get("account") or "").strip()]
    names = [row["account"].strip() for row in rows]
    if len(names) != len(set(names)) or set(names) - set(ACCOUNTS):
        print("账户重复或名称不认识，应为：" + "、".join(ACCOUNTS))
        return 2
    by_name = dict(zip(names, rows, strict=True))
    statuses = []
    for name in ACCOUNTS:
        status, detail = check(by_name[name]) if name in by_name else ("TODO", "表里没有这个账户")
        statuses.append(status)
        print(f"{status:4}  {name:9} {detail}")
    print(f"通过 {statuses.count('PASS')}/{len(ACCOUNTS)}")
    if "FAIL" in statuses:
        return 1
    return 2 if "TODO" in statuses else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
