# Exchange Dashboard

本地、单人、只读的加密交易所与盈透证券（IBKR）资产总览看板。零前端框架、零外部 CDN、单文件 HTML 输出（严格 SHA-256 CSP），凭据仅存于 macOS Keychain。

> **免责声明与数据说明**：本仓库是一个个人开源的只读 Toy Program，**不含任何下单、撤单、划转、提现或理财申赎能力**。下方截图与 `exchange-probe demo` 输出均为 **100% 合成演示数据（Synthetic Demo Data）**，不含任何真实账户信息。

![暗色主题演示看板（100% 合成演示数据）](docs/assets/demo-dark.png)

<details>
<summary>查看亮色主题与 USD 汇率折合视图（100% 合成演示数据）</summary>

![亮色主题与 USD 折合演示看板（100% 合成演示数据）](docs/assets/demo-light.png)

</details>

---

## 30 秒本地预览（无需任何 API Key）

需要 Python 3.12+ 与 [`uv`](https://docs.astral.sh/uv/)：

```bash
uv sync --extra dev --no-editable
uv run --no-editable exchange-probe demo
open reports/demo-dashboard.html
```

生成的 `reports/demo-dashboard.html` 完全离线运行，不触碰钥匙串、不创建 `accounts.yaml`，也不访问任何网络接口。

## 核心功能

- **多平台统一只读聚合**：支持 **Binance**（标准多钱包 / PM 兼容）、**Bitget-1**（经典账户）、**Bitget-2**（统一账户 UTA）、**Bybit**（统一账户）、**Gate**（统一账户）以及 **IBKR Flex Web Service v3**（EOD 证券净值、股票/期权持仓与多币种现金）。
- **CoinStats 风格双主题交互界面**：暗色 / 亮色主题一键切换、真实快照 SVG 净值曲线（实线全覆盖 / 虚线局部覆盖，零插值）、三维环形分布图（按币种 / 按资金位置 / 按交易所）、账户卡片联动筛选、24h 异动胶囊、隐私金额脱敏开关。
- **合约与持仓分析**：活跃合约仓位支持**同标的多空双腿对冲合并（Hedge Netting）**与强平安全边际条；币种持仓支持同名币种跨所加总、小额碎币过滤、币安重复 `LD*` 活期凭证隐藏，以及行展开来源溯源。
- **严谨财务口径**：全链路后端 `Decimal` / 前端 `BigInt` 精确计算；**严格区分 `USDT` 与 `USD`，不假设 `1 USDT = 1 USD`**；缺失或失败账户绝不记为零。提供基于公开 **Kraken (`USDT/USD`)** 与 **ECB Frankfurter (`USD/JPY`)** 参考汇率的 `原始分类 / 折合 USD / 折合 JPY` 切换视图。
- **API 未开放持仓的到期熔断补录**：针对 Bitget 双币赢（Dual Investment，如 `rGOOGL` / `rGOOG`）等无公开查询 API 的在途本金，提供本地弹窗管理（原子写入私有 `manual_holdings.yaml`，权限 `0600`）。支持一键保存、实时匹配本所现货价，并会在交割到期后**自动停计防重计**。

## 安全设计

- **凭据零落盘**：API Key、Secret、Passphrase 与 IBKR Flex Token 仅存于 macOS Keychain；YAML 只保存 `keychain:exchange-dashboard/<id>` 引用，命令行与日志不打印任何秘密。
- **只读白名单与权限先检**：仅允许已登记的官方主站域名与只读端点，禁止重定向与代理环境变量；每次真实探测前先自检 Key 权限，含提现权限或未知 schema 直接阻断（注：币安资金账户明细使用 `GET` 不可查，仅在明确白名单中允许只读余额查询 `POST /sapi/v1/asset/get-funding-asset`）。
- **本地私有产物**：历史快照 `reports/`、配置文件 `accounts.yaml`、补录文件 `manual_holdings.yaml` 均为私有权限（目录 `0700` / 文件 `0600`），且已默认加入 `.gitignore`。
- **强 CSP 与仅回环服务**：生成的 HTML 无任何外部资源请求，仅放行匹配 SHA-256 哈希的内联脚本；本地预览服务仅绑定 `127.0.0.1` 并校验 `Host` / `Origin`。

## 接入个人只读账户（macOS）

1. **复制配置模板**（真实 `accounts.yaml` 已被 `.gitignore` 忽略）：

   ```bash
   python3 -c 'from pathlib import Path; p=Path("accounts.yaml"); p.open("x").write(Path("accounts.example.yaml").read_text())'
   ```

   如需接入 IBKR，取消 `accounts.yaml` 底部 `ibkr` 段注释，详见 [docs/ibkr-setup.md](docs/ibkr-setup.md)。

2. **为每个账号创建专用只读 Key 并写入钥匙串**（输入不回显，切勿将密钥放入参数、环境变量或聊天记录）：

   ```bash
   uv run --no-editable exchange-probe credentials --config accounts.yaml --account bybit --confirm-read-only
   ```

   > 若 macOS 下 editable `.pth` 文件被跳过，请统一保留 `--no-editable` 参数运行 `uv run`。

3. **先跑离线计划，再按需显式执行真实只读探测**：

   ```bash
   # 离线计划（不联网、不读钥匙串）
   uv run --no-editable exchange-probe plan --config accounts.yaml

   # 显式真实只读探测（示例：仅严格只读账户）
   uv run --no-editable exchange-probe probe --config accounts.yaml --live --account bybit --account gate

   # 若使用需要额外确认仅 GET 边界的账户（币安 / 经典 Bitget / 无提现权限的 Bitget 统一账户），显式附加开关：
   uv run --no-editable exchange-probe probe --config accounts.yaml --live \
     --account binance --account bitget-1 --account bitget-2 --account bybit --account gate --account ibkr \
     --allow-unverified-earn-readonly --allow-write-key-readonly
   ```

4. **生成看板并启动本地回环预览服务**（支持页面一键「刷新实时数据」与「补录持仓」弹窗）：

   ```bash
   uv run --no-editable exchange-probe dashboard --config accounts.yaml
   uv run --no-editable python scripts/preview_portfolio.py --config accounts.yaml --port 63329 --auto-refresh 0
   ```

   浏览器打开 `http://127.0.0.1:63329/dashboard`。如需配置登录自启，见 [docs/local-service.md](docs/local-service.md)。

## 离线验证

```bash
bash scripts/verify.sh
```

完整运行打包后 CLI 启动检查、`ruff check .`、`ruff format --check .` 与全部离线合成单元测试（**213 passed**，不访问网络或钥匙串）。

## 常用文档

| 文档 | 说明 |
| --- | --- |
| [docs/ibkr-setup.md](docs/ibkr-setup.md) | IBKR Flex Web Service v3 只读接入指南 |
| [docs/endpoint-verification.md](docs/endpoint-verification.md) | 各平台只读接口清单与来源核对 |
| [docs/local-service.md](docs/local-service.md) | macOS LaunchAgent 本地常驻服务说明 |
| [docs/ACCEPTANCE.md](docs/ACCEPTANCE.md) | 网页端真实数字对账验收流程（`scripts/reconcile.py`） |
| [DESIGN.md](DESIGN.md) | 视觉系统、信息层级与双主题设计令牌 |

## 边界说明与许可

- 本项目依赖个人账号实际开通的接口权限与页面对账；单元测试通过**不代表**真实账户资产已与各所网页端完全核对。
- 以 [MIT License](LICENSE) 开源发布。
