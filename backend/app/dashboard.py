"""Private portfolio presentation of observed balances and active positions."""

import base64
import hashlib
import json
import os
from datetime import UTC, datetime
from decimal import Decimal
from html import escape
from pathlib import Path
from tempfile import NamedTemporaryFile
from zoneinfo import ZoneInfo

from app.config import Account, ManualHolding
from app.fx import load_fx_rates
from app.models import ProbeError, decimal_value
from app.portfolio_ui import ICONS, PAGE, SCRIPT, STYLE
from app.timeseries import load_portfolio_timeseries

TOKYO = ZoneInfo("Asia/Tokyo")
MODES = {"unified": "统一账户", "classic": "经典账户", "flex": "Flex 只读对账"}
STATUS = {
    "probed": "已读取",
    "partial": "部分读取",
    "blocked": "取数受阻",
    "verified": "已验证",
    "responded": "已返回",
    "failed": "失败",
    "scope_unverified": "已返回 · 范围待核对",
    "schema_unknown": "字段待验证",
    "skipped": "未请求",
}
REASONS = {
    "earn_write_permissions_unverifiable": "已知权限合格；理财写权限无法独立确认",
    "classic_earn_write_permissions_unverifiable": "已知权限合格；理财写权限无法独立确认",
    "write_capable_key_get_only": "Key 含读写类型标记（无提现权限）；本程序仅执行白名单 GET 查询",
    "key_allows_withdrawals": "API Key 含提现权限，已阻止取数",
    "key_allows_writes": (
        "接口仍报告 permType=read_and_write（Bitget 读写 Key 编辑后不会变为 readonly，"
        "需在后台新建「只读」Key 并执行 credentials --replace 更新钥匙串）"
    ),
    "authentication_failed": "接口拒绝认证请求",
    "account_mode_requires_confirmation": "账户模式待核对",
    "anchor_scope_requires_confirmation": "权益字段口径待核对",
    "manual_product_inventory_required": "理财产品覆盖待核对",
    "manual_ui_comparison_required": "页面资产待对账",
    "funding_wallet_coverage_unverified": "资金账户已按只读 GET 补采，待网页核对",
    "futures_endpoint_coverage_unverified": "合约持仓仅查活跃永续，待网页核对",
    "global_readonly_flag_verified": "API Key 只读标志已验证",
    "current_key_all_groups_readonly": "当前 API Key 全部权限组均为只读",
    "ibkr_flex_readonly_token_verified": "IBKR Flex 只读 Token 已验证",
    "ibkr_flex_token_unverified": "IBKR Flex Token 未通过校验",
    "ibkr_flex_request_rejected": "IBKR Flex 请求被拒绝",
}
ENDPOINTS = {
    "permissions": "API Key 权限",
    "wallet_overview": "官方全钱包汇总",
    "wallet_total": "官方全账户汇总",
    "unified_wallet": "统一账户钱包",
    "unified_equity": "统一账户权益",
    "funding_wallet": "资金账户",
    "funding_assets": "资金账户明细",
    "cross_margin": "全仓杠杆",
    "um_account": "U本位合约账户",
    "cm_account": "币本位合约账户",
    "fapi_um_positions": "U本位合约持仓",
    "dapi_cm_positions": "币本位合约持仓",
    "linear_usdt_positions": "USDT 合约持仓",
    "linear_usdc_positions": "USDC 合约持仓",
    "inverse_positions": "反向合约持仓",
    "usdt_futures_positions": "USDT 永续持仓",
    "classic_usdt-futures_positions": "USDT 合约持仓",
    "classic_coin-futures_positions": "币本位合约持仓",
    "classic_usdc-futures_positions": "USDC 合约持仓",
    "flexible_earn": "灵活理财",
    "locked_earn": "定期理财",
    "onchain_earn": "链上理财",
    "earn_account_assets": "理财账户总览",
    "uta_earn_savings_flexible": "统一活期理财",
    "uta_earn_savings_fixed": "统一定期理财",
    "uta_earn_elite": "统一链上赚币",
    "uta_earn_savings_account": "统一活期定期总览",
    "uta_earn_sharkfin_account": "统一鲨鱼鳍理财",
    "uta_earn_cashplus": "统一 Cash+ 理财",
    "pm_equity": "Portfolio Margin 权益",
    "pm_balances": "PM 币种余额",
    "um_positions": "PM U本位持仓",
    "cm_positions": "PM 币本位持仓",
    "classic_overview": "经典账户分类余额",
    "classic_spot_assets": "经典现货钱包",
    "spot_balances": "标准现货钱包",
    "spot_prices": "公开现货价格",
    "uta_equity": "统一账户资产",
    "uta_funding_assets": "统一资金账户",
    "flex_statement": "IBKR Flex 结单",
    "manual_holding": "手动补录（API 未开放）",
}
WALLET_LABELS = {
    "um_futures": "U本位合约",
    "cm_futures": "币本位合约",
    "futures": "合约账户",
    "earn": "理财账户",
    "finance": "余币宝理财",
    "funding": "资金账户",
    "spot": "标准现货",
    "bots": "策略机器人",
    "trading_bots": "交易机器人",
    "quant": "量化策略",
    "margin": "杠杆账户",
    "cross_margin": "全仓杠杆",
    "isolated_margin": "逐仓杠杆",
    "options": "期权账户",
    "copy_trading": "跟单账户",
    "delivery": "交割合约",
    "unified": "统一账户",
    "payment": "支付账户",
}
ANCHORS = {
    "binance": ("pm_equity", "actualEquity", "PM 权益"),
    "bybit": ("unified_wallet", "list.0.totalEquity", "统一钱包权益"),
    "bitget": ("uta_equity", "accountEquity", "统一账户权益"),
    "gate": ("unified_equity", "unified_account_total_equity", "统一账户权益"),
}
EARN_ENDPOINTS = frozenset(
    {
        "flexible_earn",
        "locked_earn",
        "onchain_earn",
        "earn_account_assets",
        "uta_earn_savings_flexible",
        "uta_earn_savings_fixed",
        "uta_earn_elite",
    }
)
PM_ENDPOINTS = frozenset({"pm_equity", "pm_balances", "um_positions", "cm_positions"})


def load_latest(root: Path, accounts: tuple[Account, ...]) -> tuple[dict, int]:
    selected = {(item.id, item.exchange, item.mode) for item in accounts}
    latest = {}
    unreadable = 0
    for path in sorted(root.glob("*/report.json")):
        if path.is_symlink() or path.parent.is_symlink():
            continue
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
            if report["live"] is False:
                continue
            if report["live"] is not True or report["schema_version"] not in {1, 2}:
                raise ValueError("Unsupported report version")
            started = datetime.fromisoformat(report["started_at"])
            finished = datetime.fromisoformat(report["finished_at"])
            if started.utcoffset() is None or finished.utcoffset() is None or finished < started:
                raise ValueError("Invalid report times")
            matching = [
                row
                for row in report["accounts"]
                if (row["account_id"], row["exchange"], row["configured_mode"]) in selected
            ]
            for row in matching:
                if row["status"] not in {"blocked", "probed", "partial"}:
                    raise ValueError("Invalid live account status")
                if not isinstance(row["endpoints"], list) or not isinstance(row["blockers"], list):
                    raise ValueError("Invalid account report")
            for row in matching:
                account_id = row["account_id"]
                if account_id not in latest or started > latest[account_id][0]:
                    latest[account_id] = started, row
        except (AttributeError, OSError, ValueError, KeyError, TypeError):
            unreadable += 1
    return latest, unreadable


def endpoint_detail(endpoint: dict) -> str:
    name, status = endpoint["name"], endpoint["status"]
    heading = escape(ENDPOINTS.get(name, name))
    parts = [escape(STATUS.get(status, status))]
    if endpoint.get("reason"):
        reason = endpoint["reason"]
        parts.append(escape(REASONS.get(reason, reason)))
    for key in ("http_status", "exchange_error_code", "exchange_error_label"):
        if key in endpoint.get("diagnostics", {}):
            parts.append(f"<code>{escape(str(endpoint['diagnostics'][key]))}</code>")
    if status in {"responded", "scope_unverified"}:
        count = endpoint.get("record_count")
        if count is not None:
            parts.append(f"返回 {escape(str(count))} 条记录")
        positions = endpoint.get("positions", [])
        if isinstance(positions, list) and positions:
            parts.append(f"活跃持仓 {len(positions)} 个")
        if endpoint.get("pagination") == "first_page_only_coverage_unverified":
            parts.append("仅首批")
        if name == "spot_prices":
            parts.append(f"保存 {len(endpoint.get('numeric_evidence', {}))} 个现货报价；非成交承诺")
        else:
            for field, value in endpoint.get("numeric_evidence", {}).items():
                parts.append(f"未对账字段 <code>{escape(field)} = {escape(value)}</code>")
        if name == "flexible_earn":
            parts.append("记录可能包含已全部赎回的产品")
    return f"<dt>{heading}</dt><dd>{' · '.join(parts)}</dd>"


def account_row(account: Account, result: tuple | None) -> str:
    label, mode = escape(account.label), MODES[account.mode]
    if result is None:
        return (
            f'<details class="detail-row"><summary><strong>{label}</strong><span>未探测</span>'
            f'<small>{mode}</small></summary><p class="inside">暂无真实探测报告。</p></details>'
        )
    started, row = result
    stamp = started.astimezone(TOKYO).strftime("%Y-%m-%d %H:%M:%S")
    endpoints = "".join(endpoint_detail(endpoint) for endpoint in row["endpoints"])
    blockers = " · ".join(escape(REASONS.get(reason, reason)) for reason in row["blockers"])
    return (
        f'<details class="detail-row"><summary><strong>{label}</strong>'
        f"<span>{STATUS[row['status']]}</span><small>{mode} · "
        f'<time datetime="{started.isoformat()}">{stamp}</time></small></summary>'
        f'<div class="inside"><p>待对账 · Key 状态：{escape(row.get("permissions", "unknown"))}</p>'
        f"<p>{blockers}</p><dl>{endpoints}</dl></div></details>"
    )


def number(value) -> Decimal | None:
    try:
        return decimal_value(value)
    except ProbeError:
        return None


def money(value: Decimal | None) -> str:
    return "—" if value is None else f"{value:,.2f}"


def price_text(value: Decimal | None) -> str:
    if value is None:
        return "—"
    abs_val = abs(value)
    if abs_val >= 1000:
        return f"{value:,.2f}"
    if abs_val >= 1:
        text = f"{value:,.4f}".rstrip("0").rstrip(".")
        return text
    if abs_val >= Decimal("0.01"):
        return f"{value:.4f}".rstrip("0").rstrip(".")
    if abs_val >= Decimal("0.0001"):
        return f"{value:.6f}".rstrip("0").rstrip(".")
    return f"{value:.8f}".rstrip("0").rstrip(".")


def asset_meta(asset: str, endpoint: str, exchange: str) -> tuple[str, str, str]:
    """Return (category_label, badge_text, badge_css_class) for CoinStats-style display."""
    upper = asset.upper()
    if exchange == "binance" and asset.startswith("LD") and endpoint == "spot_balances":
        return "活期凭证", "LD", "tok-ld"
    if upper.startswith("EQ_"):
        return "美股代币", upper[3:7] or "EQ", "tok-equity"
    if upper.startswith("OP_"):
        return "期权", "OPT", "tok-option"
    if endpoint == "flex_statement":
        return "证券持仓", upper[:4], "tok-equity"
    if endpoint == "manual_holding":
        return "双币赢在途", upper[:4], "tok-option"
    if upper in {"USDT", "USDC", "BFUSD", "FDUSD", "DAI", "USDE"}:
        return "稳定币", upper[:4], "tok-stable"
    if upper in {"WBETH", "BNSOL", "STETH", "WSTETH"}:
        return "质押生息", upper[:4], "tok-stake"
    if upper == "BTC":
        return "主流币", "BTC", "tok-btc"
    if upper == "ETH":
        return "主流币", "ETH", "tok-eth"
    if upper == "BNB":
        return "平台币", "BNB", "tok-bnb"
    if upper == "SOL":
        return "主流币", "SOL", "tok-sol"
    if upper in {"BGB", "MNT", "GT", "OKB"}:
        return "平台币", upper[:3], "tok-platform"
    if upper in {"AVAX", "ARB", "ONDO", "APT", "POL", "SUI", "WLD", "PYTH"}:
        return "主流生态", upper[:3], "tok-platform"
    return "加密资产", upper[:3], ""


def _wallet_bucket(name: str) -> str:
    lower = name.lower()
    if any(k in lower for k in ("合约", "futures", "um_futures", "cm_futures", "delivery")):
        return "futures"
    if any(k in lower for k in ("理财", "earn", "finance", "余币宝")):
        return "earn"
    if any(k in lower for k in ("资金", "现货", "funding", "spot", "统一交易账户", "unified")):
        return "funding_spot"
    return "other"


_BUCKET_META = (
    ("futures", "合约净权益", "#3b82f6"),
    ("earn", "活期/定期理财", "#16c784"),
    ("funding_spot", "资金与现货", "#8b5cf6"),
    ("other", "策略/期权/其他", "#ff9332"),
)
_DONUT_PALETTE = (
    "#f7931a",
    "#3b82f6",
    "#16c784",
    "#8b5cf6",
    "#06b6d4",
    "#ff9332",
    "#94a3b8",
)


def quantity(value: Decimal | None) -> str:
    if value is None:
        return "—"
    return format(value, "f").rstrip("0").rstrip(".") if "." in format(value, "f") else str(value)


def currency_symbol(ccy: str) -> str:
    return {"USD": "$", "JPY": "¥", "HKD": "HK$", "EUR": "€", "GBP": "£"}.get(ccy, "")


def format_fiat(value: Decimal | None, ccy: str) -> str:
    if value is None:
        return "—"
    sym = currency_symbol(ccy)
    if ccy == "JPY":
        return f"{sym}{value:,.0f} {ccy}"
    return f"{sym}{value:,.2f} {ccy}"


def manual_holding_state(item: ManualHolding, now: datetime | None = None) -> tuple[str, str]:
    """Return ('active' | 'expired', human note) for expiry-safe Dual Investment accounting."""
    if not item.settles_at:
        return "active", "长期有效"
    ref_now = now or datetime.now(UTC)
    settle_dt = datetime.fromisoformat(item.settles_at)
    if ref_now >= settle_dt:
        stamp = settle_dt.astimezone(TOKYO).strftime("%m-%d %H:%M")
        return "expired", f"已于 {stamp} 到期 · 已自动停计防重计"
    delta_sec = int((settle_dt - ref_now).total_seconds())
    days, rem = divmod(delta_sec, 86400)
    hours = rem // 3600
    if days > 0:
        return "active", f"距到期 {days}天{hours}小时"
    return "active", f"距到期 {max(1, hours)}小时"


def ibkr_statement_summary(row: dict) -> dict | None:
    for ep in row.get("endpoints", []):
        if ep.get("name") != "flex_statement" or ep.get("status") not in {
            "responded",
            "scope_unverified",
        }:
            continue
        ev = ep.get("numeric_evidence", {})
        nav_key = next((k for k in ev if k.startswith("ibkr.nav.")), None)
        if not nav_key:
            continue
        ccy = nav_key.removeprefix("ibkr.nav.")
        nav_val = number(ev.get(nav_key))
        if nav_val is None:
            continue
        items: list[tuple[str, Decimal]] = []
        for prefix, lbl in (
            (f"ibkr.stockValue.{ccy}", "证券股票"),
            (f"ibkr.optionsValue.{ccy}", "证券期权"),
            (f"ibkr.bondsValue.{ccy}", "债券"),
            (f"ibkr.cashTotal.{ccy}", "现金合计"),
        ):
            v = number(ev.get(prefix))
            if v is not None and v != 0:
                items.append((lbl, v))
        if not items:
            for k, raw in ev.items():
                if k.startswith("ibkr.cash."):
                    v = number(raw)
                    if v is not None and v != 0:
                        items.append((f"现金 {k.removeprefix('ibkr.cash.')}", v))
        raw_date = ev.get("ibkr.reportDate")
        report_date = (
            f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:8]}"
            if isinstance(raw_date, str) and len(raw_date) == 8 and raw_date.isdigit()
            else ""
        )
        return {
            "nav": nav_val,
            "currency": ccy,
            "report_date": report_date,
            "breakdown": items,
            "fx_usdjpy": number(ev.get("ibkr.fx.USDJPY")),
        }
    return None


def wallet_label(key: str) -> str:
    return WALLET_LABELS.get(key, key)


def anchor(account: Account, row: dict) -> tuple[Decimal, str] | None:
    name, field, label = ANCHORS[account.exchange]
    for endpoint in row["endpoints"]:
        if endpoint["name"] == name and endpoint["status"] == "responded":
            value = number(endpoint.get("numeric_evidence", {}).get(field))
            if value is not None:
                return value, label
    return None


def classic_categories(row: dict) -> list[tuple[str, Decimal]]:
    categories = []
    for endpoint in row["endpoints"]:
        if endpoint["name"] != "classic_overview" or endpoint["status"] not in {
            "responded",
            "scope_unverified",
        }:
            continue
        for key, raw in endpoint.get("numeric_evidence", {}).items():
            if key.startswith("accountType.") and key.endswith(".usdtBalance"):
                amount = number(raw)
                if amount is not None:
                    categories.append((key[len("accountType.") : -len(".usdtBalance")], amount))
    return categories


def binance_wallets(row: dict) -> list[tuple[str, Decimal]]:
    wallets = []
    for endpoint in row["endpoints"]:
        if endpoint["name"] != "wallet_overview" or endpoint["status"] not in {
            "responded",
            "scope_unverified",
        }:
            continue
        for key, raw in endpoint.get("numeric_evidence", {}).items():
            if key.startswith("wallet.") and key.endswith(".usdtBalance"):
                amount = number(raw)
                if amount is not None:
                    wallets.append((key[len("wallet.") : -len(".usdtBalance")], amount))
    return wallets


def uta_usdt_equity(row: dict) -> Decimal | None:
    for endpoint in row["endpoints"]:
        if endpoint["name"] == "uta_equity" and endpoint["status"] == "responded":
            return number(endpoint.get("numeric_evidence", {}).get("usdtEquity"))
    return None


def gate_wallet_total(row: dict) -> tuple[Decimal | None, list[tuple[str, Decimal]]]:
    total = None
    details = []
    for endpoint in row["endpoints"]:
        if endpoint["name"] != "wallet_total" or endpoint["status"] not in {
            "responded",
            "scope_unverified",
        }:
            continue
        evidence = endpoint.get("numeric_evidence", {})
        total = number(evidence.get("walletTotal.usdtBalance") or evidence.get("total.amount"))
        for key, raw in evidence.items():
            if key.startswith("details.") and key.endswith(".usdtBalance"):
                amount = number(raw)
                if amount is not None:
                    details.append((key[len("details.") : -len(".usdtBalance")], amount))
    return total, details


def holding_groups(account: Account, row: dict, *, now: datetime | None = None) -> list[dict]:
    has_gate_unified = account.exchange == "gate" and any(
        e["name"] == "unified_equity"
        and e["status"] in {"responded", "scope_unverified"}
        and e.get("holdings")
        for e in row["endpoints"]
    )
    has_classic_earn_overview = (
        account.exchange == "bitget"
        and account.mode == "classic"
        and any(
            e["name"] == "earn_account_assets"
            and e["status"] in {"responded", "scope_unverified"}
            and e.get("holdings")
            for e in row["endpoints"]
        )
    )
    groups = {}
    for endpoint in row["endpoints"]:
        if endpoint["status"] not in {"responded", "scope_unverified"}:
            continue
        # Gate UTA exposes identical spot balances under both unified/accounts and spot/accounts.
        if has_gate_unified and endpoint["name"] == "spot_balances":
            continue
        if has_classic_earn_overview and endpoint["name"] == "flexible_earn":
            continue
        for item in endpoint.get("holdings", []):
            if not isinstance(item, dict) or not isinstance(item.get("asset"), str):
                continue
            value = number(item.get("amount"))
            if value is None:
                continue
            key = (
                endpoint["name"],
                item.get("source"),
                item["asset"],
                item.get("product_id"),
                item.get("source_record"),
            )
            group = groups.setdefault(
                key,
                {
                    "asset": item["asset"],
                    "account": account,
                    "endpoint": endpoint["name"],
                    "fields": {},
                },
            )
            group["fields"][item.get("field")] = (value, item)
    output = []
    for group in groups.values():
        fields = group["fields"]
        endpoint_name = group["endpoint"]
        is_earn = endpoint_name in EARN_ENDPOINTS
        priority = (
            (
                "current_amount",
                "amount",
                "holdAmount",
                "holdingAmount",
                "totalAmount",
                "lent_amount",
                "availableAmount",
            )
            if is_earn
            else (
                "marginBalance",
                "netAsset",
                "balance",
                "walletBalance",
                "totalWalletBalance",
                "equity",
                "available",
            )
        )
        chosen = next((fields[key] for key in priority if key in fields), None)
        if endpoint_name == "spot_balances" and "free" in fields and "locked" in fields:
            chosen = (
                fields["free"][0] + fields["locked"][0],
                {**fields["free"][1], "field": "free + locked"},
            )
        elif endpoint_name == "spot_balances" and "available" in fields and "locked" in fields:
            chosen = (
                fields["available"][0] + fields["locked"][0],
                {**fields["available"][1], "field": "available + locked"},
            )
        elif endpoint_name == "funding_assets" and "free" in fields:
            locked = fields.get("locked", (Decimal(0),))[0]
            freeze = fields.get("freeze", (Decimal(0),))[0]
            withdrawing = fields.get("withdrawing", (Decimal(0),))[0]
            chosen = (
                fields["free"][0] + locked + freeze + withdrawing,
                {**fields["free"][1], "field": "free + locked + freeze"},
            )
        elif endpoint_name == "classic_spot_assets" and "available" in fields:
            frozen = fields.get("frozen", (Decimal(0),))[0]
            locked = fields.get("locked", (Decimal(0),))[0]
            chosen = (
                fields["available"][0] + frozen + locked,
                {**fields["available"][1], "field": "available + frozen + locked"},
            )
        elif endpoint_name == "unified_equity" and "available" in fields:
            freeze = fields.get("freeze", (Decimal(0),))[0]
            borrowed = fields.get("borrowed", (Decimal(0),))[0]
            chosen = (
                fields["available"][0] + freeze - borrowed,
                {**fields["available"][1], "field": "available + freeze - borrowed"},
            )
        if endpoint_name == "flex_statement":
            if "position" in fields:
                chosen = fields["position"]
                group["valuation"] = fields.get("positionValue")
                group["unit_price_native"] = (
                    fields["markPrice"][0] if "markPrice" in fields else None
                )
            elif "endingCash" in fields:
                chosen = fields["endingCash"]
                group["valuation"] = fields["endingCash"]
                group["unit_price_native"] = Decimal("1")
            else:
                continue
            if chosen[0] == 0:
                continue
            group["quantity"], group["evidence"] = chosen
            output.append(group)
            continue
        # A fully redeemed zero-principal Earn record is not a current holding.
        if chosen is None or (chosen[0] == 0 and is_earn):
            continue
        if chosen[0] == 0 and all(value[0] == 0 for value in fields.values()):
            continue
        group["quantity"], group["evidence"] = chosen
        group["valuation"] = fields.get("usdValue")
        output.append(group)
    ref_now = now or datetime.now(UTC)
    for index, item in enumerate(account.manual_holdings):
        state, note = manual_holding_state(item, ref_now)
        if state == "expired":
            # Auto circuit-breaker: stop counting after settlement to prevent double-count.
            continue
        evidence = {"field": item.label, "source": "manual_holdings"}
        output.append(
            {
                "account": account,
                "endpoint": "manual_holding",
                "asset": item.asset,
                "fields": {"manual": (item.amount, evidence)},
                "quantity": item.amount,
                "evidence": evidence,
                "valuation": None,
                "record": f"manual.{index}",
                "manual_meta": {
                    "settles_at": item.settles_at,
                    "strike_price": item.strike_price,
                    "status_note": note,
                },
            }
        )
    return output


def position_items(account: Account, row: dict) -> list[dict]:
    items = []
    for endpoint in row["endpoints"]:
        if endpoint["status"] not in {"responded", "scope_unverified"}:
            continue
        for pos in endpoint.get("positions", []):
            if not isinstance(pos, dict) or not isinstance(pos.get("symbol"), str):
                continue
            size = number(pos.get("size"))
            if size is None or size == 0:
                continue
            items.append(
                {
                    "account": account,
                    "endpoint": endpoint["name"],
                    "symbol": pos["symbol"],
                    "side": pos.get("side") or "net",
                    "size": size,
                    "entry_price": number(pos.get("entry_price")),
                    "mark_price": number(pos.get("mark_price")),
                    "liq_price": number(pos.get("liq_price")),
                    "unrealized_pnl": number(pos.get("unrealized_pnl")),
                    "pnl_currency": pos.get("pnl_currency") or "USDT",
                    "notional": number(pos.get("notional")),
                    "margin": number(pos.get("margin")),
                    "leverage": number(pos.get("leverage")),
                    "margin_mode": pos.get("margin_mode"),
                    "category": pos.get("category") or endpoint["name"],
                }
            )
    items.sort(
        key=lambda p: (
            -(abs(p["unrealized_pnl"]) if p["unrealized_pnl"] is not None else Decimal(0)),
            p["symbol"],
        )
    )
    return items


def price_holdings(groups: list[dict], latest: dict) -> None:
    books: dict[str, dict[str, Decimal]] = {}
    changes: dict[str, dict[str, Decimal]] = {}
    for _, row in sorted(latest.values(), key=lambda item: item[0]):
        for endpoint in row["endpoints"]:
            if endpoint["name"] != "spot_prices" or endpoint["status"] != "responded":
                continue
            ex = row.get("exchange", "bybit")
            book = books.setdefault(ex, {})
            chg = changes.setdefault(ex, {})
            for field, raw in endpoint.get("numeric_evidence", {}).items():
                if field.endswith(".lastPrice"):
                    value = number(raw)
                    if value is not None and value > 0:
                        book[field[: -len(".lastPrice")]] = value
                elif field.endswith(".change24hPct"):
                    value = number(raw)
                    if value is not None:
                        chg[field[: -len(".change24hPct")]] = value
    for group in groups:
        group.update(
            estimate=None,
            usdt_estimate=None,
            estimate_source=None,
            estimate_symbols=(),
            unit_price_usdt=None,
            change_24h_pct=None,
        )
        asset = group["asset"]
        upper_asset = asset.upper()
        is_ld = (
            group["account"].exchange == "binance"
            and asset.startswith("LD")
            and group["endpoint"] == "spot_balances"
        )
        if not is_ld:
            if upper_asset == "USDT":
                group["usdt_estimate"] = group["quantity"]
                group["unit_price_usdt"] = Decimal("1")
                src, syms = group["account"].exchange, ()
            else:
                exchange = group["account"].exchange
                src = exchange if exchange in books else "bybit"
                book = books.get(src, {})
                direct = upper_asset + "USDT"
                rate, syms = book.get(direct), (direct,)
                if rate is None:
                    # Actual traded cross quotes only; never strip LD or peg USDC/WBETH/BNSOL.
                    for bridge in ("ETH", "SOL", "BTC", "BNB", "USDC"):
                        cross, quote = upper_asset + bridge, bridge + "USDT"
                        if cross in book and quote in book:
                            rate, syms = book[cross] * book[quote], (cross, quote)
                            break
                if rate is not None:
                    group["usdt_estimate"] = group["quantity"] * rate
                    group["unit_price_usdt"] = rate
                elif "btcValuation" in group.get("fields", {}) and "BTCUSDT" in book:
                    btc_val = group["fields"]["btcValuation"][0]
                    if btc_val > 0:
                        group["usdt_estimate"] = btc_val * book["BTCUSDT"]
                        if group["quantity"] > 0:
                            group["unit_price_usdt"] = group["usdt_estimate"] / group["quantity"]
                        syms = ("BTC估值", "BTCUSDT")
                chg_pct = changes.get(src, {}).get(direct)
                if chg_pct is not None:
                    group["change_24h_pct"] = chg_pct
            if group["valuation"] is None and group["usdt_estimate"] is not None:
                group["estimate"] = group["usdt_estimate"]
                group["estimate_source"], group["estimate_symbols"] = src, syms


def render_holding(group: dict, *, portfolio_total_usdt: Decimal | None = None) -> str:
    account, evidence = group["account"], group["evidence"]
    asset, amount = group["asset"], group["quantity"]
    valuation = group["valuation"]
    estimate = group.get("estimate")
    value = valuation[0] if valuation else estimate
    val_currency = (
        (valuation[1].get("currency") or "USD")
        if valuation
        else ("USDT" if estimate is not None else "")
    )
    currency = val_currency
    if valuation:
        value_text = format_fiat(value, val_currency)
    elif estimate is not None:
        value_text = f"≈ {money(value)} USDT"
    else:
        value_text = "—"
    scope = ENDPOINTS.get(group["endpoint"], group["endpoint"])
    field = evidence["field"]
    label = f"{field} · 原币数量"
    fields = group.get("fields", {})
    if group["endpoint"] in {"um_account", "cm_account"} and "walletBalance" in fields:
        wb = fields["walletBalance"][0]
        upnl = fields.get("unrealizedProfit", (Decimal(0),))[0]
        if upnl != 0:
            label = f"净保证金余额（钱包 {money(wb)} / 未实现 {money(upnl)}）"
    if valuation:
        label += " / " + ("钱包估值" if account.exchange == "bybit" else "币种权益估值")
    if estimate is not None and not valuation:
        if asset == "USDT":
            label += " · 原币金额（USDT）"
        else:
            source = {
                "binance": "币安",
                "bitget": "Bitget",
                "bybit": "Bybit",
                "gate": "Gate",
            }.get(group.get("estimate_source"), "Bybit")
            path = " × ".join(group.get("estimate_symbols", ()))
            label += f" · {source}现货价参考，非兑付价值"
            if path:
                label += " · " + path
    is_ld = (
        account.exchange == "binance"
        and asset.startswith("LD")
        and group["endpoint"] == "spot_balances"
    )
    if group["endpoint"] in EARN_ENDPOINTS:
        label += " · 理财持仓明细"
    elif group["endpoint"] == "manual_holding":
        meta = group.get("manual_meta", {})
        extra = f" · {meta['status_note']}" if meta.get("status_note") else ""
        if meta.get("strike_price") is not None:
            extra += f" · 行权价 {price_text(meta['strike_price'])}"
        label += f" · 配置手动补录（非 API 自动读取）{extra}"
    elif group["endpoint"] == "flex_statement":
        label = f"IBKR EOD 持仓 · {evidence.get('semantics', '')} · 计价 {val_currency}"
    elif is_ld:
        label += " · LD活期凭证未换算，不重复计入理财估值"
    usdt_est = group.get("usdt_estimate")
    unit_price = group.get("unit_price_usdt")
    if unit_price is None:
        unit_price = group.get("unit_price_native")
    chg_pct = group.get("change_24h_pct")
    cat_label, badge_text, badge_cls = asset_meta(asset, group["endpoint"], account.exchange)
    amt_attr = format(amount, "f")
    val_attr = format(value, "f") if value is not None else ""
    usdt_attr = format(usdt_est, "f") if usdt_est is not None else ""
    price_attr = format(unit_price, "f") if unit_price is not None else ""
    chg_attr = format(chg_pct, "f") if chg_pct is not None else ""
    ld_attr = ' data-ld="true"' if is_ld else ""
    if chg_pct is not None:
        chg_cls = "up" if chg_pct > 0 else ("down" if chg_pct < 0 else "flat")
        chg_sign = "+" if chg_pct > 0 else ""
        chg_html = f'<span class="chg-pill {chg_cls}">{chg_sign}{chg_pct:.2f}%</span>'
    else:
        chg_html = "—"
    if usdt_est is not None and portfolio_total_usdt and portfolio_total_usdt > 0 and usdt_est > 0:
        wt_pct = usdt_est / portfolio_total_usdt * Decimal(100)
        wt_text = "<0.1%" if wt_pct < Decimal("0.05") else f"{wt_pct:.1f}%"
        wt_bar = min(Decimal(100), max(Decimal(2), wt_pct))
        weight_html = (
            f'<span class="weight-cell"><span>{wt_text}</span>'
            f'<span class="w-track"><span class="w-fill" style="width:{wt_bar:.1f}%">'
            "</span></span></span>"
        )
    else:
        weight_html = "—"
    chev_svg = ICONS["chevron"].replace('width="20" height="20"', 'class="chev"')
    return (
        f'<tr data-row="detail" data-account="{escape(account.id)}" '
        f'data-account-label="{escape(account.label)}" data-scope="{escape(scope)}" '
        f'data-asset="{escape(asset)}" data-quantity="{amt_attr}" data-currency="{currency}" '
        f'data-value="{val_attr}" data-usdt="{usdt_attr}" data-unit-price="{price_attr}" '
        f'data-change24h="{chg_attr}" data-category="{escape(cat_label)}" '
        f'data-badge-cls="{escape(badge_cls)}" data-badge-text="{escape(badge_text)}" '
        f'data-provenance="{escape(label)}"{ld_attr}>'
        f'<td><div class="coin">{chev_svg}'
        f'<span class="coin-mark {badge_cls}">{escape(badge_text)}</span>'
        f'<div class="coin-text"><div class="coin-line"><span>{escape(asset)}</span>'
        f'<span class="cat-tag">{escape(cat_label)}</span></div>'
        f'<span class="scope" title="{escape(label)}">{escape(account.label)} · {escape(scope)}'
        "</span></div></div></td>"
        f'<td class="num">{price_text(unit_price)}</td>'
        f'<td class="num">{chg_html}</td>'
        f'<td class="num"><span class="maskable">{quantity(amount)}</span></td>'
        f'<td class="num"><strong><span class="maskable">{value_text}</span></strong></td>'
        f'<td class="num">{weight_html}</td></tr>'
    )


def render_position(pos: dict) -> str:
    account = pos["account"]
    symbol = pos["symbol"]
    side = pos["side"]
    side_text = {"long": "做多", "short": "做空"}.get(side, "净持仓")
    side_cls = side if side in {"long", "short"} else "net"
    lev = f" {quantity(pos['leverage'])}x" if pos["leverage"] is not None else ""
    mmode = {"cross": "全仓", "isolated": "逐仓"}.get(pos.get("margin_mode"), "")
    mode_suffix = f'<span class="sub-num">{escape(mmode)}</span>' if mmode else ""
    mark = pos["mark_price"]
    entry = pos["entry_price"]
    liq = pos["liq_price"]
    mark_str = price_text(mark)
    entry_str = f"均 {price_text(entry)}" if entry is not None else "均 —"
    liq_dist: Decimal | None = None
    if mark is not None and mark > 0 and liq is not None and liq > 0:
        liq_dist = abs(mark - liq) / mark * Decimal(100)
        bar_cls = (
            "safe"
            if liq_dist >= Decimal(40)
            else ("caution" if liq_dist >= Decimal(15) else "danger")
        )
        bar_w = min(Decimal(100), max(Decimal(4), liq_dist))
        liq_label = ">999%" if liq_dist > Decimal(999) else f"{liq_dist:.1f}%"
        liq_html = (
            f'<span class="liq-cell">{liq_label}<span class="liq-track">'
            f'<span class="liq-fill {bar_cls}" style="width:{bar_w:.1f}%"></span></span></span>'
            f'<span class="sub-num">强平 {price_text(liq)}</span>'
        )
    else:
        liq_html = "—"
    eff_notional = pos["notional"]
    if eff_notional is None and mark is not None:
        eff_notional = abs(pos["size"]) * mark
    if pos["notional"] is not None and pos["margin"] is not None:
        exposure = (
            f'<span class="maskable">保证金 {money(pos["margin"])}</span>'
            f'<span class="sub-num maskable">名义 {money(pos["notional"])}</span>'
        )
    elif pos["margin"] is not None:
        exposure = (
            f'<span class="maskable">保证金 {money(pos["margin"])} '
            f"{escape(pos['pnl_currency'])}</span>"
        )
    elif pos["notional"] is not None:
        exposure = (
            f'<span class="maskable">名义 {money(pos["notional"])} '
            f"{escape(pos['pnl_currency'])}</span>"
        )
    else:
        exposure = "—"
    pnl = pos["unrealized_pnl"]
    roe_attr = ""
    roe_html = ""
    if pnl is not None and pos["margin"] is not None and pos["margin"] > 0:
        roe = pnl / pos["margin"] * Decimal(100)
        roe_sign = "+" if roe > 0 else ""
        roe_attr = format(roe, "f")
        roe_html = f'<span class="sub-num">ROE {roe_sign}{roe:.1f}%</span>'
    if pnl is not None:
        sign = "+" if pnl > 0 else ""
        pnl_cls = "pnl-pos" if pnl > 0 else "pnl-neg" if pnl < 0 else ""
        pnl_html = (
            f'<span class="{pnl_cls}"><span class="maskable">{sign}{money(pnl)} '
            f"{escape(pos['pnl_currency'])}</span></span>{roe_html}"
        )
        pnl_attr = str(pnl)
    else:
        pnl_html = "—"
        pnl_attr = ""
    return (
        f'<tr data-account="{escape(account.id)}" data-account-label="{escape(account.label)}" '
        f'data-symbol="{escape(symbol)}" data-side="{escape(side)}" data-size="{pos["size"]}" '
        f'data-pnl="{pnl_attr}" data-pnl-currency="{escape(pos["pnl_currency"])}" '
        f'data-entry="{format(entry, "f") if entry is not None else ""}" '
        f'data-mark="{format(mark, "f") if mark is not None else ""}" '
        f'data-liq="{format(liq, "f") if liq is not None else ""}" '
        f'data-notional="{format(eff_notional, "f") if eff_notional is not None else ""}" '
        f'data-margin="{format(pos["margin"], "f") if pos["margin"] is not None else ""}" '
        f'data-leverage="{format(pos["leverage"], "f") if pos["leverage"] is not None else ""}" '
        f'data-margin-mode="{escape(pos.get("margin_mode") or "")}" '
        f'data-category="{escape(str(pos["category"]))}" '
        f'data-roe="{roe_attr}" '
        f'data-liq-dist="{format(liq_dist, "f") if liq_dist is not None else ""}">'
        f"<td><strong>{escape(symbol)}</strong></td>"
        f'<td>{escape(account.label)}<span class="scope">{escape(str(pos["category"]))}</span></td>'
        f'<td><span class="side-badge {side_cls}">{side_text}{escape(lev)}</span>{mode_suffix}</td>'
        f'<td class="num"><span class="maskable">{quantity(pos["size"])}</span></td>'
        f'<td class="num">{mark_str}<span class="sub-num">{entry_str}</span></td>'
        f'<td class="num">{liq_html}</td>'
        f'<td class="num">{exposure}</td>'
        f'<td class="num">{pnl_html}</td></tr>'
    )


def account_summary(
    account: Account,
    row: dict,
    own_groups: list[dict],
    own_positions: list[dict] | None = None,
    *,
    prefer_usdt: bool = False,
) -> dict:
    """Compute disjoint per-account reference totals without double-counting."""
    if account.exchange == "ibkr":
        ibkr = ibkr_statement_summary(row)
        if ibkr is not None:
            ccy = ibkr["currency"]
            date_suffix = f" · 结单日 {ibkr['report_date']}" if ibkr["report_date"] else ""
            return {
                "usdt_total": None,
                "usd_anchor": None,
                "broker_nav": (ibkr["nav"], ccy, ibkr["report_date"]),
                "fx_usdjpy": ibkr["fx_usdjpy"],
                "unit": f"{ccy} · IBKR EOD 净资产",
                "breakdown": ibkr["breakdown"],
                "summary_note": (
                    " · ".join(f"{n} {format_fiat(v, ccy)}" for n, v in ibkr["breakdown"][:3])
                    + date_suffix
                ),
                "positions": 0,
            }
    own_positions = own_positions or []
    wallets = binance_wallets(row)
    categories = classic_categories(row)
    gate_total, gate_details = gate_wallet_total(row)
    usd_data = anchor(account, row)
    uta_usdt = uta_usdt_equity(row) if account.exchange == "bitget" else None

    manual_usdt = sum(
        (
            g["estimate"]
            for g in own_groups
            if g["endpoint"] == "manual_holding" and g.get("estimate") is not None
        ),
        Decimal(0),
    )

    if wallets:
        total = sum((val for _, val in wallets), Decimal(0)) + manual_usdt
        nonzero = sorted(
            [(wallet_label(name), val) for name, val in wallets if val != 0],
            key=lambda x: x[1],
            reverse=True,
        )
        if manual_usdt > 0:
            nonzero.append(("手动补录持仓", manual_usdt))
        return {
            "usdt_total": total,
            "usd_anchor": None,
            "unit": "USDT · 官方多钱包汇总",
            "breakdown": nonzero,
            "summary_note": " · ".join(f"{name} {money(val)}" for name, val in nonzero[:3]),
            "positions": len(own_positions),
        }
    if categories:
        total = sum((val for _, val in categories), Decimal(0)) + manual_usdt
        ordered = sorted(
            [(wallet_label(name), val, name) for name, val in categories],
            key=lambda x: x[1],
            reverse=True,
        )
        nonzero = [(label, val) for label, val, _ in ordered if val != 0]
        breakdown_rows = [(f"{raw}（{label}）", val) for label, val, raw in ordered]
        if manual_usdt > 0:
            nonzero.append(("手动补录持仓", manual_usdt))
            breakdown_rows.append(("manual（手动补录持仓）", manual_usdt))
        return {
            "usdt_total": total,
            "usd_anchor": None,
            "unit": f"USDT · {len(categories)} 类子钱包汇总",
            "breakdown": breakdown_rows,
            "summary_note": " · ".join(f"{label} {money(val)}" for label, val in nonzero[:3]),
            "positions": len(own_positions),
        }
    if gate_total is not None:
        nonzero = sorted(
            [(wallet_label(name), val) for name, val in gate_details if val != 0],
            key=lambda x: x[1],
            reverse=True,
        )
        if manual_usdt > 0:
            nonzero.append(("手动补录持仓", manual_usdt))
        return {
            "usdt_total": gate_total + manual_usdt,
            "usd_anchor": None,
            "unit": "USDT · 官方全账户汇总",
            "breakdown": nonzero,
            "summary_note": " · ".join(f"{name} {money(val)}" for name, val in nonzero[:3]),
            "positions": len(own_positions),
        }

    if uta_usdt is not None and prefer_usdt:
        uta_fund = sum(
            (
                g["estimate"]
                for g in own_groups
                if g["endpoint"] == "uta_funding_assets" and g.get("estimate") is not None
            ),
            Decimal(0),
        )
        savings_est = sum(
            (
                g["estimate"]
                for g in own_groups
                if g["endpoint"] in {"uta_earn_savings_flexible", "uta_earn_savings_fixed"}
                and g.get("estimate") is not None
            ),
            Decimal(0),
        )
        other_earn = sum(
            (
                g["estimate"]
                for g in own_groups
                if g["endpoint"]
                in (EARN_ENDPOINTS - {"uta_earn_savings_flexible", "uta_earn_savings_fixed"})
                and g.get("estimate") is not None
            ),
            Decimal(0),
        )
        savings_anchor = Decimal(0)
        shark_usdt = Decimal(0)
        for ep in row["endpoints"]:
            if ep["name"] == "uta_earn_savings_account" and ep["status"] == "responded":
                val = number(ep.get("numeric_evidence", {}).get("usdtAmount"))
                if val is not None and val > 0:
                    savings_anchor = val
            elif ep["name"] == "uta_earn_sharkfin_account" and ep["status"] == "responded":
                shark = number(ep.get("numeric_evidence", {}).get("usdtSubscribeAmount"))
                if shark is not None and shark > 0:
                    shark_usdt = shark
        uta_earn = max(savings_est, savings_anchor) + other_earn + shark_usdt
        breakdown = [("统一交易账户", uta_usdt)]
        if uta_earn != 0:
            breakdown.append(("理财账户（活期/定期）", uta_earn))
        if uta_fund != 0:
            breakdown.append(("资金账户", uta_fund))
        if manual_usdt != 0:
            breakdown.append(("手动补录（双币赢等）", manual_usdt))
        return {
            "usdt_total": uta_usdt + uta_earn + uta_fund + manual_usdt,
            "usd_anchor": None,
            "unit": (
                "USDT · 统一与理财汇总"
                if (uta_earn != 0 or manual_usdt != 0)
                else "USDT · 统一账户资产"
            ),
            "breakdown": breakdown,
            "summary_note": " · ".join(f"{name} {money(val)}" for name, val in breakdown),
            "positions": len(own_positions),
        }

    # For Bybit (or accounts without a single USDT wallet-total endpoint):
    # Earn + Funding are separate from the USD unified_wallet anchor.
    separate_usdt_groups = [
        g
        for g in own_groups
        if g["endpoint"]
        in (EARN_ENDPOINTS | {"funding_wallet", "uta_funding_assets", "manual_holding"})
        and g.get("estimate") is not None
    ]
    if separate_usdt_groups:
        usdt_sub = sum((g["estimate"] for g in separate_usdt_groups), Decimal(0))
        earn_sub = sum(
            (g["estimate"] for g in separate_usdt_groups if g["endpoint"] in EARN_ENDPOINTS),
            Decimal(0),
        )
        fund_sub = sum(
            (
                g["estimate"]
                for g in separate_usdt_groups
                if g["endpoint"] in {"funding_wallet", "uta_funding_assets"}
            ),
            Decimal(0),
        )
        manual_sub = sum(
            (g["estimate"] for g in separate_usdt_groups if g["endpoint"] == "manual_holding"),
            Decimal(0),
        )
        breakdown = []
        if earn_sub > 0:
            breakdown.append(("理财持仓", earn_sub))
        if fund_sub > 0:
            breakdown.append(("资金账户", fund_sub))
        if manual_sub > 0:
            breakdown.append(("手动补录持仓", manual_sub))
        parts = [f"{name} {money(val)} USDT" for name, val in breakdown]
        if usd_data:
            parts.append(f"另{usd_data[1]} ${money(usd_data[0])} USD")
        return {
            "usdt_total": usdt_sub,
            "usd_anchor": usd_data,
            "unit": "USDT · 理财与资金账户",
            "breakdown": breakdown,
            "summary_note": " · ".join(parts),
            "positions": len(own_positions),
        }

    return {
        "usdt_total": None,
        "usd_anchor": usd_data,
        "unit": "USD" if usd_data else "",
        "breakdown": [],
        "summary_note": "",
        "positions": len(own_positions),
    }


def _breakdown_details(
    summary: str,
    items: list[tuple[str, Decimal]],
    positions: int,
    *,
    unit: str = "USDT",
) -> str:
    if not items and not positions:
        return ""
    rows = "".join(
        "<div><span>"
        f"{escape(name)}</span><span>"
        f"{format_fiat(val, unit) if unit != 'USDT' else f'{money(val)} USDT'}</span></div>"
        for name, val in items
    )
    pos_line = (
        f"<div><span>活跃合约仓位</span><span>{positions} 个（已含于合约净权益）</span></div>"
        if positions
        else ""
    )
    return (
        f'<details class="card-categories"><summary>{escape(summary)}</summary>'
        f'<div class="card-breakdown">{rows}{pos_line}</div></details>'
    )


def _breakdown_buckets(items: list[tuple[str, Decimal]]) -> dict[str, Decimal]:
    totals = {
        "futures": Decimal(0),
        "earn": Decimal(0),
        "funding_spot": Decimal(0),
        "other": Decimal(0),
    }
    for name, val in items:
        if val > 0:
            totals[_wallet_bucket(name)] += val
    return totals


def _seg_bar_html(items: list[tuple[str, Decimal]]) -> str:
    buckets = _breakdown_buckets(items)
    total = sum(buckets.values(), Decimal(0))
    if total <= 0:
        return ""
    spans = []
    for key, label, color in _BUCKET_META:
        val = buckets[key]
        if val <= 0:
            continue
        pct = val / total * Decimal(100)
        spans.append(
            f'<span style="width:{pct:.2f}%;background:{color}" title="{label} {pct:.1f}%"></span>'
        )
    return f'<div class="seg-bar" aria-hidden="true">{"".join(spans)}</div>' if spans else ""


def account_card(
    account: Account,
    result: tuple | None,
    groups: list[dict] | None = None,
    positions: list[dict] | None = None,
    *,
    prefer_usdt: bool = False,
    share_pct: Decimal | None = None,
) -> str:
    amount, unit, caption = "—", "尚未读取资产 · 不计为 0", MODES[account.mode]
    category_detail = ""
    seg_bar = ""
    state, tone, stamp = "未探测", "warn", ""
    if result:
        started, row = result
        own = [g for g in (groups or []) if g["account"].id == account.id]
        own_pos = [p for p in (positions or []) if p["account"].id == account.id]
        summary = account_summary(account, row, own, own_pos, prefer_usdt=prefer_usdt)
        wallets = binance_wallets(row)
        categories = classic_categories(row)
        gate_total, _ = gate_wallet_total(row)
        uta_usdt = uta_usdt_equity(row) if account.exchange == "bitget" and prefer_usdt else None
        data = summary["usd_anchor"]
        broker_nav = summary.get("broker_nav")
        seg_bar = _seg_bar_html(summary["breakdown"]) if broker_nav is None else ""

        if broker_nav is not None:
            nav_val, nav_ccy, _ = broker_nav
            amount = (
                f"{currency_symbol(nav_ccy)}{nav_val:,.0f}"
                if nav_ccy == "JPY"
                else f"{currency_symbol(nav_ccy)}{money(nav_val)}"
            )
            unit = summary["unit"]
            caption = escape(summary["summary_note"] or "IBKR Flex 结单")
            if summary["breakdown"]:
                category_detail = _breakdown_details(
                    f"查看 {len(summary['breakdown'])} 项分项",
                    summary["breakdown"],
                    0,
                    unit=nav_ccy,
                )
        elif wallets or categories or gate_total is not None or uta_usdt is not None:
            amount = f"≈ {money(summary['usdt_total'])}"
            unit = summary["unit"]
            caption = escape(summary["summary_note"] or MODES[account.mode])
            if uta_usdt is not None:
                active_manual = [
                    m for m in account.manual_holdings if manual_holding_state(m)[0] == "active"
                ]
                if active_manual:
                    notes = [manual_holding_state(m)[1] for m in active_manual]
                    caption += " · 含双币赢在途（" + "；".join(notes[:2]) + "）"
                else:
                    caption += " · 不含双币赢（Bitget 无公开 API）"
                if any(
                    e["name"].startswith("uta_")
                    and e["name"].endswith("_positions")
                    and e.get("diagnostics", {}).get("exchange_error_code") == "40014"
                    for e in row["endpoints"]
                ):
                    caption += " · 合约仓位需交易查看权限"
            detail_label = f"查看 {len(summary['breakdown'])} 项分项" + (
                f" · {len(own_pos)} 个仓位" if own_pos else ""
            )
            category_detail = _breakdown_details(detail_label, summary["breakdown"], len(own_pos))
        elif summary["usdt_total"] is not None and account.exchange == "bybit":
            amount = f"≈ {money(summary['usdt_total'])}"
            unit = summary["unit"]
            caption = escape(summary["summary_note"])
            if len(summary["breakdown"]) > 1 or own_pos:
                category_detail = _breakdown_details(
                    "查看分项明细", summary["breakdown"], len(own_pos)
                )
        else:
            if data:
                amount, unit, caption = f"${money(data[0])}", "USD", data[1] + " · 未完整覆盖"
            spot_all = [g for g in own if g["endpoint"] == "spot_balances"]
            spot = [g for g in spot_all if g.get("estimate") is not None]
            if spot_all and not data:
                subtotal = sum((g["estimate"] for g in spot), Decimal(0))
                complete = len(spot) == len(spot_all)
                amount, unit = (
                    (f"≈ {money(subtotal)}", "USDT · 仅现货，非账户总额")
                    if complete
                    else ("待核对", "账户总额尚未核对")
                )
                suffix = "仅现货" if complete else "不完整，不是账户余额"
                spot_ratio = f"{len(spot)} / {len(spot_all)}"
                caption = (
                    f"现货已估值 {spot_ratio}：≈ {money(subtotal)} USDT（{suffix}）"
                    if spot
                    else f"现货已读取 {len(spot_all)} 条，估值未完成"
                )
            earn_all = [g for g in own if g["endpoint"] in EARN_ENDPOINTS]
            earn = [g for g in earn_all if g.get("estimate") is not None]
            if earn:
                subtotal = sum((g["estimate"] for g in earn), Decimal(0))
                earn_ratio = f"{len(earn)} / {len(earn_all)}"
                caption += f"<br>理财已估值 {earn_ratio}：≈ {money(subtotal)} USDT（单列）"
            elif earn_all:
                caption += f"<br>理财已读取 {len(earn_all)} 条，估值未完成"

        unpriced_manual = [
            g["asset"]
            for g in own
            if g["endpoint"] == "manual_holding" and g.get("estimate") is None
        ]
        if unpriced_manual:
            caption += (
                f" · 手动补录 {escape('、'.join(unpriced_manual))} 未匹配本所现货价"
                "（仅列示数量，未计入总额）"
            )

        read = any(
            e["name"] != "permissions" and e["status"] in {"responded", "scope_unverified"}
            for e in row["endpoints"]
        )
        non_pm_failures = any(
            e["name"] not in PM_ENDPOINTS and e["status"] in {"failed", "skipped", "schema_unknown"}
            for e in row["endpoints"]
        )
        if read:
            if row["status"] == "probed":
                state = "已读取"
            elif account.exchange == "binance" and wallets and not non_pm_failures:
                state = "已读取 · 标准账户"
            else:
                state = "部分读取"
            tone = "good"
            if row.get("permissions") == "read_only_queries":
                state += " · 仅 GET 查询"
        elif row.get("permissions") == "unsafe":
            state, tone = "Key 安全检查未通过", "bad"
            caption = (
                "Bitget 读写 Key 编辑后仍为 read_and_write；"
                "请新建「只读」Key 并用 --replace 更新钥匙串"
            )
        elif row["status"] == "blocked":
            state = (
                "连接被拒绝" if "authentication_failed" in row["blockers"] else "本地规则阻止取数"
            )
        else:
            state = "已连接 · 资产接口待排查"
        age = (datetime.now(UTC) - started).total_seconds()
        stamp = started.astimezone(TOKYO).strftime("%m-%d %H:%M:%S")
        if age > 900:
            stamp += " · 历史快照"
    short, ex_cls = {
        "binance": ("BN", "ex-bn"),
        "bitget": ("BG", "ex-bg"),
        "bybit": ("BY", "ex-by"),
        "gate": ("GT", "ex-gt"),
        "ibkr": ("IB", "ex-ib"),
    }[account.exchange]
    share_html = (
        f'<span class="acct-share">{share_pct:.1f}%</span>' if share_pct is not None else ""
    )
    glyph = ICONS["good" if tone == "good" else "warn"]
    amt_markup = amount if amount in {"—", "待核对"} else f'<span class="maskable">{amount}</span>'
    return (
        f'<article class="account-card" data-account-card="{escape(account.id)}" '
        f'data-account-label="{escape(account.label)}" tabindex="0" '
        f'aria-label="筛选 {escape(account.label)} 账户">'
        f'<div class="account-top"><div class="account-brand">'
        f'<span class="exchange-icon {ex_cls}">{short}</span>{escape(account.label)}</div>'
        f"{share_html}</div>"
        f'<div class="amount">{amt_markup}</div><div class="unit">{unit}</div>'
        f"{seg_bar}"
        f'<p class="account-caption">{caption}</p>{category_detail}'
        f'<div class="state {tone}">{glyph}{state}</div>'
        f"<time>{stamp}</time></article>"
    )


def _build_alloc_payload(
    usdt_accounts: list[tuple[Account, Decimal]],
    independent_usd_anchors: list[tuple[Account, Decimal, str]],
    bucket_totals: dict[str, Decimal],
    groups: list[dict],
) -> tuple[dict, str, str, str, list[tuple[str, Decimal, str]], str]:
    """Return (alloc_payload_dict, title, unit, note, table_rows, static_fallback_html)."""
    payload: dict[str, dict] = {}
    if usdt_accounts:
        positive = sum((v for _, v in usdt_accounts if v > 0), Decimal(0))
        ex_items = []
        table_rows = []
        for idx, (acc, val) in enumerate(sorted(usdt_accounts, key=lambda x: x[1], reverse=True)):
            pct = (val / positive * 100) if positive > 0 and val > 0 else Decimal(0)
            ex_items.append(
                {
                    "name": acc.label,
                    "value": money(val),
                    "unit": "USDT",
                    "pct": f"{pct:.1f}",
                    "color": _DONUT_PALETTE[idx % len(_DONUT_PALETTE)],
                }
            )
            table_rows.append((acc.label, val, "USDT"))
        payload["exchange"] = {
            "items": ex_items,
            "unit": "USDT 参考占比",
            "note": "按各交易所互斥钱包与理财的 USDT 参考总额计算占比；未读取账户不计为零。",
            "center_val": f"{len(usdt_accounts)} 账户",
            "center_label": "按交易所",
        }
        b_pos = sum((v for v in bucket_totals.values() if v > 0), Decimal(0))
        b_items = []
        for key, label, color in _BUCKET_META:
            val = bucket_totals.get(key, Decimal(0))
            if val <= 0:
                continue
            pct = (val / b_pos * 100) if b_pos > 0 else Decimal(0)
            b_items.append(
                {
                    "name": label,
                    "value": money(val),
                    "unit": "USDT",
                    "pct": f"{pct:.1f}",
                    "color": color,
                }
            )
        payload["bucket"] = {
            "items": b_items,
            "unit": "资金位置占比",
            "note": "按各账户互斥钱包分项归类为合约/理财/资金现货/策略期权四类。",
            "center_val": f"{len(b_items)} 类别",
            "center_label": "按位置",
        }
        coin_map: dict[str, Decimal] = {}
        for g in groups:
            is_ld = (
                g["account"].exchange == "binance"
                and g["asset"].startswith("LD")
                and g["endpoint"] == "spot_balances"
            )
            if is_ld:
                continue
            est = g.get("usdt_estimate")
            if est is None or est <= 0:
                continue
            k = g["asset"].upper()
            coin_map[k] = coin_map.get(k, Decimal(0)) + est
        c_total = sum(coin_map.values(), Decimal(0))
        c_items = []
        if c_total > 0:
            ordered = sorted(coin_map.items(), key=lambda x: x[1], reverse=True)
            top = ordered[:6]
            rest = sum((v for _, v in ordered[6:]), Decimal(0))
            for idx, (sym, val) in enumerate(top):
                pct = val / c_total * 100
                c_items.append(
                    {
                        "name": sym,
                        "value": money(val),
                        "unit": "USDT",
                        "pct": f"{pct:.1f}",
                        "color": _DONUT_PALETTE[idx % len(_DONUT_PALETTE)],
                    }
                )
            if rest > 0:
                pct = rest / c_total * 100
                c_items.append(
                    {
                        "name": "其他",
                        "value": money(rest),
                        "unit": "USDT",
                        "pct": f"{pct:.1f}",
                        "color": _DONUT_PALETTE[-1],
                    }
                )
        payload["coin"] = {
            "items": c_items,
            "unit": "已估值币种占比",
            "note": "按已估值明细（剔除重复 LD 凭证）计算币种权重，不含无逐币拆分的子钱包差额。",
            "center_val": f"{len(coin_map)} 币种",
            "center_label": "按币种",
        }
        return (
            payload,
            "资产分布",
            "USDT 参考占比",
            payload["coin"]["note"],
            table_rows,
            "",
        )

    positive = sum((v for _, v, _ in independent_usd_anchors if v > 0), Decimal(0))
    table_rows = [(a.label, val, "USD") for a, val, _ in independent_usd_anchors]
    if len(independent_usd_anchors) >= 2:
        ex_items = []
        for idx, (acc, val, _) in enumerate(
            sorted(independent_usd_anchors, key=lambda x: x[1], reverse=True)
        ):
            pct = (val / positive * 100) if positive > 0 and val > 0 else Decimal(0)
            ex_items.append(
                {
                    "name": acc.label,
                    "value": money(val),
                    "unit": "USD",
                    "pct": f"{pct:.1f}",
                    "color": _DONUT_PALETTE[idx % len(_DONUT_PALETTE)],
                }
            )
        note = "仅比较已读取的 USD 权益。未读取账户及 USDT 余额未参与占比。"
        fallback = ""
    else:
        ex_items = []
        note = "少于两个账户返回 USD 权益，暂不绘制账户占比。"
        fallback = '<div class="empty">暂无 USD 权益数据</div>'
    payload["exchange"] = {
        "items": ex_items,
        "unit": "已读取 USD 权益",
        "note": note,
        "center_val": f"{len(independent_usd_anchors)} 账户",
        "center_label": "USD 锚点",
    }
    payload["bucket"] = {
        "items": [],
        "unit": "资金位置占比",
        "note": note,
        "center_val": "—",
        "center_label": "",
    }
    payload["coin"] = {
        "items": [],
        "unit": "已估值币种占比",
        "note": note,
        "center_val": "—",
        "center_label": "",
    }
    return payload, "账户资产分布", "已读取 USD 权益", note, table_rows, fallback


def _summarize_run_account(
    account: Account,
    row: dict,
    price_state: dict[str, dict[str, Decimal]],
) -> tuple[Decimal | None, Decimal | None, bool]:
    """Compute (usdt_total, usd_anchor, has_read) for one historical report account."""
    has_read = any(
        e.get("name") != "permissions" and e.get("status") in {"responded", "scope_unverified"}
        for e in row.get("endpoints", [])
    )
    if not has_read:
        return None, None, False
    own_groups = holding_groups(account, row)
    own_pos = position_items(account, row)
    synth_latest = {
        ex: (
            datetime.now(UTC),
            {
                "exchange": ex,
                "endpoints": [
                    {
                        "name": "spot_prices",
                        "status": "responded",
                        "numeric_evidence": {f"{s}.lastPrice": str(p) for s, p in book.items()},
                    }
                ],
            },
        )
        for ex, book in price_state.items()
    }
    price_holdings(own_groups, synth_latest)
    summary = account_summary(account, row, own_groups, own_pos, prefer_usdt=True)
    usd_val = summary["usd_anchor"][0] if summary["usd_anchor"] is not None else None
    return summary["usdt_total"], usd_val, True


def _build_movers_html(groups: list[dict]) -> str:
    agg: dict[str, list] = {}
    for g in groups:
        is_ld = (
            g["account"].exchange == "binance"
            and g["asset"].startswith("LD")
            and g["endpoint"] == "spot_balances"
        )
        if is_ld:
            continue
        asset = g["asset"].upper()
        if asset in {"USDT", "USDC", "BFUSD", "FDUSD", "DAI"}:
            continue
        est = g.get("usdt_estimate")
        chg = g.get("change_24h_pct")
        if est is None or chg is None:
            continue
        cur = agg.setdefault(asset, [Decimal(0), chg])
        cur[0] += est
    movers = [(sym, val[1]) for sym, val in agg.items() if val[0] >= Decimal(10)]
    if not movers:
        return ""
    movers.sort(key=lambda x: abs(x[1]), reverse=True)
    chips = []
    for sym, chg in movers[:3]:
        cls = "up" if chg > 0 else ("down" if chg < 0 else "")
        sign = "+" if chg > 0 else ""
        chips.append(
            f'<span class="mover-chip">{escape(sym)} '
            f'<span class="{cls}">{sign}{chg:.2f}%</span></span>'
        )
    return f'<div class="movers num"><span>24h 异动：</span>{"".join(chips)}</div>'


def _build_risk_strip(positions: list[dict]) -> str:
    usdt_pos = [p for p in positions if p["pnl_currency"] == "USDT"]
    if not usdt_pos:
        return ""
    long_n = Decimal(0)
    short_n = Decimal(0)
    pnl_sum = Decimal(0)
    for p in usdt_pos:
        n = p["notional"]
        if n is None and p["mark_price"] is not None:
            n = abs(p["size"]) * p["mark_price"]
        if n is not None:
            if p["side"] == "long":
                long_n += n
            elif p["side"] == "short":
                short_n += n
        if p["unrealized_pnl"] is not None:
            pnl_sum += p["unrealized_pnl"]
    net = long_n - short_n
    net_cls = "up" if net > 0 else ("down" if net < 0 else "")
    net_sign = "+" if net > 0 else ""
    pnl_cls = "up" if pnl_sum > 0 else ("down" if pnl_sum < 0 else "")
    pnl_sign = "+" if pnl_sum > 0 else ""
    return (
        '<div class="risk-strip num">'
        f'<span>多头名义 <b class="maskable" id="risk-long">{money(long_n)}</b></span>'
        f'<span>空头名义 <b class="maskable" id="risk-short">{money(short_n)}</b></span>'
        f'<span>净敞口 <b class="maskable {net_cls}" id="risk-net">'
        f"{net_sign}{money(net)} USDT</b></span>"
        f'<span>合计未实现 <b class="maskable {pnl_cls}" id="risk-pnl">'
        f"{pnl_sign}{money(pnl_sum)} USDT</b></span>"
        "</div>"
    )


def manual_holding_pricing_map(
    accounts: tuple[Account, ...],
    latest: dict,
    *,
    now: datetime | None = None,
) -> dict[tuple[str, str], Decimal | None]:
    """Return {(account_id, asset_upper): unit_price_usdt_or_None} for active manual holdings."""
    groups: list[dict] = []
    for account in accounts:
        if account.id not in latest:
            continue
        _, row = latest[account.id]
        groups.extend(holding_groups(account, row, now=now))
    price_holdings(groups, latest)
    pricing: dict[tuple[str, str], Decimal | None] = {}
    for group in groups:
        if group["endpoint"] != "manual_holding":
            continue
        key = (group["account"].id, group["asset"].upper())
        pricing[key] = group.get("unit_price_usdt")
    return pricing


def render_portfolio(
    accounts: tuple[Account, ...],
    latest: dict,
    unreadable: int = 0,
    *,
    history: dict | None = None,
    dust_threshold: Decimal = Decimal("1"),
    fx_rates: dict | None = None,
    now: datetime | None = None,
) -> str:
    ref_now = now or datetime.now(UTC)
    groups, positions, read_count = [], [], 0
    expired_items: list[tuple[Account, ManualHolding, str]] = []
    for account in accounts:
        for item in account.manual_holdings:
            st, note = manual_holding_state(item, ref_now)
            if st == "expired":
                expired_items.append((account, item, note))
        if account.id not in latest:
            continue
        _, row = latest[account.id]
        groups.extend(holding_groups(account, row, now=ref_now))
        positions.extend(position_items(account, row))
        if any(
            e["name"] != "permissions" and e["status"] in {"responded", "scope_unverified"}
            for e in row["endpoints"]
        ):
            read_count += 1
    price_holdings(groups, latest)

    has_native_usdt = any(
        account.id in latest
        and account_summary(
            account,
            latest[account.id][1],
            [g for g in groups if g["account"].id == account.id],
            [p for p in positions if p["account"].id == account.id],
            prefer_usdt=False,
        )["usdt_total"]
        is not None
        for account in accounts
    )
    usdt_accounts: list[tuple[Account, Decimal]] = []
    independent_usd_anchors: list[tuple[Account, Decimal, str]] = []
    broker_totals: dict[str, Decimal] = {}
    broker_fx_usdjpy: Decimal | None = None
    bucket_totals = {k: Decimal(0) for k, _, _ in _BUCKET_META}
    acct_summary_map: dict[str, Decimal] = {}
    for account in accounts:
        if account.id not in latest:
            continue
        _, row = latest[account.id]
        own_groups = [g for g in groups if g["account"].id == account.id]
        own_pos = [p for p in positions if p["account"].id == account.id]
        summary = account_summary(account, row, own_groups, own_pos, prefer_usdt=has_native_usdt)
        if summary.get("broker_nav") is not None:
            nav_val, nav_ccy, _ = summary["broker_nav"]
            broker_totals[nav_ccy] = broker_totals.get(nav_ccy, Decimal(0)) + nav_val
            if broker_fx_usdjpy is None and summary.get("fx_usdjpy") is not None:
                broker_fx_usdjpy = summary["fx_usdjpy"]
        if summary["usdt_total"] is not None:
            usdt_accounts.append((account, summary["usdt_total"]))
            acct_summary_map[account.id] = summary["usdt_total"]
            b = _breakdown_buckets(summary["breakdown"])
            for k, v in b.items():
                bucket_totals[k] += v
        if summary["usd_anchor"] is not None:
            independent_usd_anchors.append((account, *summary["usd_anchor"]))

    usdt_secondary = ""
    usdt_grand_total: Decimal | None = None
    crypto_count = len([a for a in accounts if a.exchange != "ibkr"]) or len(accounts)
    denom_label = "加密账户" if crypto_count != len(accounts) else "账户"
    if usdt_accounts:
        hero_title = "组合参考总资产"
        hero_pill = f"USDT 参考汇总 · {len(usdt_accounts)} / {crypto_count} {denom_label}"
        usdt_grand_total = sum((val for _, val in usdt_accounts), Decimal(0))
        total_display = f"≈ {money(usdt_grand_total)}"
        total_currency = "USDT"
        total_note = (
            f"来自 {len(usdt_accounts)} / {crypto_count} 个{denom_label}的互斥钱包与理财汇总；"
            "未读取部分不计为零。"
        )
        if independent_usd_anchors:
            usd_sum = sum((val for _, val, _ in independent_usd_anchors), Decimal(0))
            usd_names = "、".join(
                f"{escape(a.label)} ${money(val)}" for a, val, _ in independent_usd_anchors
            )
            usdt_secondary = (
                '<p class="secondary-money maskable-host">'
                f"另有独立 USD 钱包权益 ${money(usd_sum)} USD"
                f'<span class="currency"> · {usd_names} · 未假设 1 USD = 1 USDT，不混加</span></p>'
            )
        positive_total = sum((val for _, val in usdt_accounts if val > 0), Decimal(0))
    else:
        hero_title, hero_pill = "已读取钱包权益", "USD · 覆盖不完整"
        total = (
            sum((value for _, value, _ in independent_usd_anchors), Decimal(0))
            if independent_usd_anchors
            else None
        )
        total_display = "$" + money(total) if total is not None else "—"
        total_currency = "USD"
        total_note = (
            f"来自 {len(independent_usd_anchors)} / {len(accounts)} 个账户；未读取部分不计为零。"
        )
        positive_total = Decimal(0)

    alloc_payload, alloc_title, alloc_unit, alloc_note, alloc_data, alloc_static = (
        _build_alloc_payload(usdt_accounts, independent_usd_anchors, bucket_totals, groups)
    )

    groups.sort(
        key=lambda g: (
            0 if g.get("estimate") is not None else 1 if g["valuation"] is not None else 2,
            -(
                abs(g.get("estimate"))
                if g.get("estimate") is not None
                else (g["valuation"][0] if g["valuation"] else Decimal(0))
            ),
        )
    )
    ld_count = sum(
        1
        for g in groups
        if g["account"].exchange == "binance"
        and g["asset"].startswith("LD")
        and g["endpoint"] == "spot_balances"
    )
    ld_toggle = (
        '<label class="toggle" '
        'title="币安标准现货接口返回的 LD* 代币是活期理财凭证，已包含在理财持仓中">'
        f'<input id="hide-ld" type="checkbox" checked>'
        f"<span>隐藏 LD 凭证 ({ld_count})</span></label>"
        if ld_count
        else ""
    )
    pos_accounts = len({p["account"].id for p in positions})
    pos_sub = f"{pos_accounts} 个账户" if pos_accounts else "暂无活跃"
    pos_summary = (
        f"{len(positions)} 个活跃持仓 · 分布于 {pos_accounts} 个账户"
        if positions
        else "0 个活跃持仓"
    )
    # Detect whether any account+symbol has both long and short legs for default Hedge Netting.
    pair_sides: dict[tuple[str, str, str], set[str]] = {}
    for p in positions:
        pair_sides.setdefault((p["account"].id, p["symbol"], p["pnl_currency"]), set()).add(
            p["side"]
        )
    has_hedged = any("long" in s and "short" in s for s in pair_sides.values())

    warning = (
        '<p class="status-warn" role="status">'
        f"有 {unreadable} 份报告无法读取，显示最近可用结果。</p>"
        if unreadable
        else ""
    )
    latest_time = max((item[0] for item in latest.values()), default=None)
    stamp = (
        latest_time.astimezone(TOKYO).strftime("更新于 %m-%d %H:%M:%S（东京）")
        if latest_time
        else "尚未取数"
    )
    sync_tone = (
        "good" if read_count == len(accounts) and accounts else ("warn" if read_count else "bad")
    )
    chart_table = (
        '<details class="chart-data"><summary>查看数据表</summary><table>'
        '<thead><tr><th>名称</th><th class="num">金额</th><th class="num">占比</th></tr></thead>'
        '<tbody id="alloc-table-body">'
        + "".join(
            f"<tr><td>{escape(label)}</td>"
            f'<td class="num">{money(value)} {unit}</td><td class="num">—</td></tr>'
            for label, value, unit in alloc_data
        )
        + "</tbody></table></details>"
        if alloc_data
        else ""
    )
    cards_html = []
    for a in accounts:
        share_pct = None
        if a.id in acct_summary_map and positive_total > 0 and acct_summary_map[a.id] > 0:
            share_pct = acct_summary_map[a.id] / positive_total * Decimal(100)
        cards_html.append(
            account_card(
                a,
                latest.get(a.id),
                groups,
                positions,
                prefer_usdt=has_native_usdt,
                share_pct=share_pct,
            )
        )
    ui_dust = max(dust_threshold, Decimal("1"))
    dust_label = quantity(ui_dust)
    if broker_totals:
        broker_parts = " · ".join(
            format_fiat(val, ccy) for ccy, val in sorted(broker_totals.items())
        )
        broker_strip_html = (
            '<div class="broker-strip">'
            f"<span>IBKR 证券净值（EOD）</span>"
            f'<b class="maskable">{escape(broker_parts)}</b>'
            '<span class="muted">与加密 USDT 分栏展示</span></div>'
        )
    else:
        broker_strip_html = ""
    if expired_items:
        exp_desc = "；".join(
            f"{escape(a.label)} {escape(m.asset)} {quantity(m.amount)}（{escape(note)}）"
            for a, m, note in expired_items
        )
        expired_banner_html = (
            f'<div class="expired-banner" role="alert">{ICONS["clock"]}'
            f"<div><strong>手动补录已到期停计提醒：</strong>{exp_desc}。</div>"
            '<button type="button" class="btn" id="expired-manage-btn">管理补录</button></div>'
        )
    else:
        expired_banner_html = ""

    rates_map = dict(fx_rates.get("rates", {})) if isinstance(fx_rates, dict) else {}
    sources_map = dict(fx_rates.get("sources", {})) if isinstance(fx_rates, dict) else {}
    if "USDJPY" not in rates_map and broker_fx_usdjpy is not None:
        rates_map["USDJPY"] = str(broker_fx_usdjpy)
        sources_map["USDJPY"] = "IBKR Flex"
    usdt_usd_rate = rates_map.get("USDTUSD")
    usd_jpy_rate = rates_map.get("USDJPY")
    usd_anchor_sum = sum((v for _, v, _ in independent_usd_anchors), Decimal(0))
    fx_payload = {
        "available": bool(usdt_usd_rate and usd_jpy_rate),
        "usdt_usd": usdt_usd_rate,
        "usd_jpy": usd_jpy_rate,
        "eur_usd": None,
        "rates": rates_map,
        "sources": sources_map,
        "fx_date": fx_rates.get("fx_date") if isinstance(fx_rates, dict) else None,
        "fetched_at": fx_rates.get("fetched_at") if isinstance(fx_rates, dict) else None,
        "crypto_usdt": format(usdt_grand_total, "f") if usdt_grand_total is not None else "0",
        "crypto_usd_anchor": format(usd_anchor_sum, "f"),
        "broker_totals": {k: format(v, "f") for k, v in broker_totals.items()},
    }
    fx_disabled_attr = "" if fx_payload["available"] else " disabled"
    fx_tip = (
        "按公开参考汇率实时折算总览（点击切换）"
        if fx_payload["available"]
        else (
            "尚未获取真实汇率（点击「刷新实时数据」拉取公开 "
            "USDT/USD 与 USD/JPY 后启用，不虚构 1:1）"
        )
    )
    fx_json = escape(json.dumps(fx_payload, ensure_ascii=False), quote=True)

    history_json = escape(json.dumps(history or {}, ensure_ascii=False), quote=True)
    alloc_json = escape(json.dumps(alloc_payload, ensure_ascii=False), quote=True)
    replacements = {
        "STYLE": STYLE,
        "SCRIPT": SCRIPT,
        "SCRIPT_HASH": "sha256-"
        + base64.b64encode(hashlib.sha256(SCRIPT.encode()).digest()).decode(),
        "LOGO": ICONS["logo"],
        "NAV1": ICONS["overview"],
        "NAV2": ICONS["accounts"],
        "NAV_POS": ICONS["positions"],
        "NAV3": ICONS["holdings"],
        "NAV4": ICONS["diagnostics"],
        "REFRESH": ICONS["refresh"],
        "SORT": ICONS["sort"],
        "EYE": ICONS["eye"],
        "EYE_OFF": ICONS["eye_off"],
        "SUN": ICONS["sun"],
        "MOON": ICONS["moon"],
        "INFO": ICONS["info"],
        "WARN": ICONS["warn"],
        "PLUS": ICONS["plus"],
        "CLOSE": ICONS["close"],
        "BROKER_STRIP": broker_strip_html,
        "EXPIRED_BANNER": expired_banner_html,
        "FX_JSON": fx_json,
        "FX_DISABLED": fx_disabled_attr,
        "FX_TIP": escape(fx_tip, quote=True),
        "SYNC_TONE": sync_tone,
        "TIME": stamp,
        "HERO_TITLE": escape(hero_title),
        "HERO_PILL": escape(hero_pill),
        "TOTAL": total_display,
        "TOTAL_CURRENCY": total_currency,
        "TOTAL_NOTE": escape(total_note),
        "TOTAL_USDT_RAW": format(usdt_grand_total, "f") if usdt_grand_total is not None else "",
        "DUST_RAW": format(ui_dust, "f"),
        "DUST_LABEL": escape(dust_label),
        "HISTORY_JSON": history_json,
        "ALLOC_JSON": alloc_json,
        "MOVERS": _build_movers_html(groups),
        "READ": str(read_count),
        "COUNT": str(len(accounts)),
        "POSITION_COUNT": str(len(positions)),
        "POSITION_SUB": escape(pos_sub),
        "POS_SUMMARY": escape(pos_summary),
        "RISK_STRIP": _build_risk_strip(positions),
        "HEDGE_CHECKED": "checked" if has_hedged else "",
        "HOLDING_COUNT": str(len(groups)),
        "USDT": usdt_secondary,
        "ALLOCATION_TITLE": escape(alloc_title),
        "ALLOCATION_UNIT": escape(alloc_unit),
        "ALLOCATION_NOTE": escape(alloc_note),
        "ALLOCATION_STATIC": alloc_static,
        "ALLOCATION_TABLE": chart_table,
        "WARNING": warning,
        "CARDS": "".join(cards_html),
        "GRID_CLS": " cols-6" if len(accounts) == 6 else "",
        "OPTIONS": "".join(
            f'<option value="{escape(a.id)}">{escape(a.label)}</option>' for a in accounts
        ),
        "POSITIONS": "".join(render_position(pos) for pos in positions),
        "POS_EMPTY_HIDDEN": "hidden" if positions else "",
        "HOLDINGS": "".join(
            render_holding(group, portfolio_total_usdt=usdt_grand_total) for group in groups
        ),
        "EMPTY_HIDDEN": "hidden" if groups else "",
        "LD_TOGGLE": ld_toggle,
        "ROWS": "".join(account_row(a, latest.get(a.id)) for a in accounts),
    }
    page = PAGE
    for key, value in replacements.items():
        page = page.replace(f"__{key}__", value)
    return page


def write_dashboard(
    accounts: tuple[Account, ...],
    root: Path,
    *,
    dust_threshold: Decimal = Decimal("0.11"),
) -> Path:
    if root.is_symlink():
        raise ValueError("Report root must not be a symbolic link")
    latest, unreadable = load_latest(root, accounts)
    history = load_portfolio_timeseries(root, accounts, _summarize_run_account)
    fx_rates = load_fx_rates(root)
    page = render_portfolio(
        accounts,
        latest,
        unreadable,
        history=history,
        dust_threshold=dust_threshold,
        fx_rates=fx_rates,
    )
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = root / "dashboard.html"
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=root, delete=False) as output:
        temporary = Path(output.name)
        try:
            os.chmod(temporary, 0o600)
            output.write(page)
            output.close()
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)
    return path
