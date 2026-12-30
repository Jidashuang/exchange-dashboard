# IBKR（盈透证券）Flex Web Service v3 只读接入指南

本方案使用 IBKR 官方 **Flex Web Service API v3**（`ndcdyn.interactivebrokers.com`，**支持日本 IBSJ 账号**）。
Token 仅拥有预先配置的报表读取权限，**物理上没有下单、划转或出金能力**，也无需常驻 Java 客户端或每日 2FA 保活。

> 注意：Activity Flex Query 默认提供**前一交易日收盘（EOD）结算快照**（非盘中毫秒行情）。

---

## 1. 在 IBKR Client Portal 创建 Activity Flex Query

1. 登录 IBKR Client Portal（日本 IBSJ 或全球主站均可）。
2. 进入 **Performance & Reports（业绩与报告）→ Flex Queries**。
3. 在 **Activity Flex Query** 区域点击 **`+`** 新建查询：
   - **Query Name**：`Dashboard ReadOnly Snapshot`
   - **Sections（勾选以下 3 项即可）**：
     - **Net Asset Value (NAV) in Base Currency** → 勾选 `Total`, `Cash`, `Stock`, `Options`, `Bonds`（或 `Equity Summary by Report Date in Base`）
     - **Cash Report** → 勾选 `Currency`, `Ending Cash`, `Ending Settled Cash`
     - **Open Positions** → 勾选 `Symbol`, `Currency`, `Asset Category`, `Position`, `Mark Price`, `Position Value`, `FIFO P&L Unrealized`, `FX Rate to Base`, `Level of Detail`（选择 **Summary**）
   - **Format**：选择 **`XML`**
   - **Period**：选择 **`Last Business Day`**（推荐）
   - **Include Account Information**：可取消勾选（程序在内存中会主动丢弃 `accountId` / 姓名 / 地址等 PII，仅提取财务数值）
4. 保存后记录纯数字的 **Query ID**。

## 2. 启用 Flex Web Service 并生成只读 Token

1. 回到 **Flex Queries** 主页，点击右上角 **Flex Web Service Configuration** 齿轮图标。
2. 开启 **Flex Web Service Status**，生成并复制你的 **Current Token**（建议有效期选 1 年，过期后重新执行第 4 步 `--replace`）。
3. **切勿将 Token 或 Query ID 粘贴进聊天或写入 YAML。**

## 3. 启用本地 `accounts.yaml` 并取消 `ibkr` 注释

在本机终端执行（如果尚无 `accounts.yaml`）：

```bash
cd /path/to/exchange-dashboard
cp -n accounts.example.yaml accounts.yaml
```

打开 `accounts.yaml`，取消文件底部 `ibkr` 段的注释：

```yaml
  - id: ibkr
    exchange: ibkr
    label: IBKR
    mode: flex
    key_ref: keychain:exchange-dashboard/ibkr
```

## 4. 将 Token 与 Query ID 写入 macOS 钥匙串

在本机交互终端运行（输入不回显）：

```bash
cd /path/to/exchange-dashboard
uv run --no-editable exchange-probe credentials --config accounts.yaml --account ibkr --confirm-read-only
```

- 提示 `IBKR Flex Token (hidden):` → 粘贴 Current Token
- 提示 `IBKR Activity Flex Query ID (hidden):` → 粘贴纯数字 Query ID

## 5. 首次探测与刷新看板

```bash
uv run --no-editable exchange-probe probe --config accounts.yaml --live --account ibkr
uv run --no-editable exchange-probe dashboard --config accounts.yaml
```

如需让常驻看板服务（`127.0.0.1:63329`）也使用 `accounts.yaml` 而不是 `accounts.example.yaml`，编辑 `~/Library/LaunchAgents/com.local.exchange-dashboard.plist` 中 `--config` 参数指向 `/path/to/exchange-dashboard/accounts.yaml`，然后执行：

```bash
launchctl bootout "gui/$(id -u)/com.local.exchange-dashboard"
launchctl bootstrap "gui/$(id -u)" "$HOME/Library/LaunchAgents/com.local.exchange-dashboard.plist"
```

## 6. 关于 Bitget 双币赢（`rGOOGL` 等）

在看板右上角点击 **「补录持仓」**，选择 `Bitget-2`、填入 `rGOOGL` 数量及**可选的到期交割时间（东京时区）**：
- 数据保存在本地私有的 `manual_holdings.yaml`（权限 `0600`，不改动 API Key 配置）。
- **到期前**：自动按 Bitget 实时 `RGOOGLUSDT` 现货价估值并计入 `Bitget-2` 与组合总资产。
- **到期后**：系统自动熔断停计该笔记录并在看板顶部提醒，**彻底防止本金回流 API 账户后资产被重复计算**。
