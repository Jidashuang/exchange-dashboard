"""Private phase-0 evidence, no raw payloads and no overwriting prior reports."""

import json
import os
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from app.models import RunReport

CHECKLIST = (
    "逐账号确认实际账户模式与 API 所见范围一致。",
    "列出实际持有的所有理财产品；Bitget 两账号分别列清。",
    "记录同一时刻 App/网页总资产及计价币种，确认锚点定义。",
    "逐项确认资金、现货、合约、借贷、理财是否已被锚点包含。",
    "检查理财分页：未遍历完的列表不能视为完整覆盖。",
    "未覆盖产品登记为手动资产，先确认是否已包含在锚点内，防止重复相加。",
    "确认稳定币兑 USD 价格来源，不能把 USDT 数字当 USD。",
    "逐账号核对强平价和保证金模式；缺失字段不能自行估算。",
    "只有全部覆盖/对账检查完成并由用户确认，才通过门槛一。",
)


def render_markdown(report: RunReport) -> str:
    local_time = datetime.fromisoformat(report.started_at).astimezone(ZoneInfo("Asia/Tokyo"))
    mode = (
        "已请求真实探测；实际读取见各账号结果"
        if report.live
        else "离线计划（未读取钥匙串、未联网）"
    )
    lines = [
        "# 第 0 阶段：四交易所只读覆盖核对报告",
        "",
        f"- 批次：`{report.run_id}`",
        f"- 东京时间：{local_time.isoformat()}",
        f"- 模式：{mode}",
        "- 门槛一：**未通过，等待实际覆盖核对与用户确认**",
        "- 此报告是私人本地产物，不要公开上传。",
        "",
        "## 账号结果",
        "",
        "| 账号 | 交易所 | 配置模式 | 状态 | 权限 | 模式已验证 | 覆盖已验证 | 对账 |",
        "| --- | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for account in report.accounts:
        lines.append(
            f"| {account.account_id} | {account.exchange} | {account.configured_mode} | "
            f"{account.status} | {account.permissions} | "
            f"{'是' if account.mode_verified else '否'} | "
            f"{'是' if account.coverage_verified else '否'} | "
            f"{'已对账' if account.reconciled else '未对账'} |"
        )
    for account in report.accounts:
        lines += ["", f"### {account.account_id}", ""]
        for reason in account.blockers:
            lines.append(f"- 阻塞：`{reason}`")
        for endpoint in account.endpoints:
            lines.append(
                f"- `{endpoint.name}` `GET {endpoint.path}`：**{endpoint.status}**"
                + (f"（{endpoint.reason}）" if endpoint.reason else "")
            )
            for diagnostic_name, value in endpoint.diagnostics.items():
                lines.append(f"  - 安全诊断 `{diagnostic_name}`：`{value}`")
            if endpoint.docs:
                lines.append(f"  - 官方文档：{endpoint.docs}")
            if endpoint.scope:
                lines.append(f"  - 覆盖边界：{endpoint.scope}")
            if endpoint.observed_at:
                lines.append(f"  - 读取时间（UTC）：{endpoint.observed_at}")
            if endpoint.record_count is not None:
                lines.append(f"  - 本次返回记录数：{endpoint.record_count}（不等于完整覆盖）")
            if endpoint.positions:
                lines.append(f"  - 活跃合约持仓数：{len(endpoint.positions)}")
            for field_name, value in endpoint.numeric_evidence.items():
                lines.append(f"  - API 原始数值 `{field_name}`：`{value}`（未认定为 USD 净资产）")
            if endpoint.pagination != "not_applicable":
                lines.append(f"  - 分页状态：`{endpoint.pagination}`")
    lines += ["", "## 门槛一人工核对", ""]
    lines.extend(f"- [ ] {item}" for item in CHECKLIST)
    lines += ["", "## 边界", ""]
    lines.extend(f"- {note}" for note in report.notes)
    return "\n".join(lines) + "\n"


def write_report(report: RunReport, root: Path) -> Path:
    if root.is_symlink():
        raise ValueError("Report root must not be a symbolic link")
    root.mkdir(parents=True, exist_ok=True)
    directory = root / report.run_id
    directory.mkdir(mode=0o700)  # Unique ID, fail rather than overwrite on collision.
    contents = {
        "report.json": json.dumps(asdict(report), ensure_ascii=False, indent=2) + "\n",
        "report.md": render_markdown(report),
    }
    for name, content in contents.items():
        descriptor = os.open(directory / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            stream.write(content)
    return directory
