# 第 0 阶段：官方文档核对记录

核对日期：2026-12-16。证据为官方公开文档；**不是五账号的真实接口实测结果**。未调用交易、提现或任何理财写接口。

可执行 GET 清单在 `backend/app/catalog.py`，每个条目包含主机、路径、参数、官方来源、覆盖边界。配置不能添加自定义路径或服务地址。

## 权限检查

| 账号 | 文档确认的 GET 路径 | 校验规则 | 尚未解决的边界 |
| --- | --- | --- | --- |
| 币安 | `api.binance.com/sapi/v1/account/apiRestrictions` | 必须有有效的读取/交易/提现/划转等布尔字段；开启写权限或未知能力则阻塞 | 没有统一的全局只读/Earn-write 标志。即使交易提现关闭，也不能从这份响应独立证明每一种理财写能力都被关闭；当前保持 `unknown`，只输出权限报告，不继续资产探测 |
| Bitget-1 经典 | `api.bitget.com/api/v2/spot/account/info` | `data.authorities` 文档代码；任何写代码拒绝，未知代码不推断 | 无全局只读或明确 Earn 权限字段；已知读取代码全部安全仍不足以证明理财写权限关闭，保持 `unknown` |
| Bitget-2 统一 | `api.bitget.com/api/v3/account/info` | `data.permType` 必须等于 `readonly`，并有权限列表；`read_and_write` 拒绝 | 账号身份、真实模式仍需人工与 UI 对照；权限类别名称不等于可写 |
| Bybit 统一 | `api.bybit.com/v5/user/query-api` | `result.readOnly` 必须为整数 1；主账号 `isMaster=true`、`parentUid="0"`，统一模式 `uta=1` | 不因 `Order`、`SpotTrade`、`Earn` 等类别字符串误判为可写；全局只读标志决定写能力 |
| Gate 统一 | `api.gateio.ws/api/v4/account/main_keys` | 成功返回后，只匹配当前 Key；`state=1`，所有 `perms[].read_only` 严格为 true | 文档未明确保证只读 Key 可访问；示例 `key` 为字符串但类型定义有矛盾。不可获取、匹配不唯一、字段未知都阻塞。不要为获取该接口提升 Key 权限 |

### Bitget 经典账户权限代码

- 读：`coor cpor stor smor ttor wtor taxr chor p2pr pllr`。
- 写：`coow cpow stow smow ttow wtow wwow chow p2p pllw taxw`。
- `wwow` 是提现、`wtow` 是划转、`p2p` 是 P2P 写；未知代码不能按后缀或猜测认定只读。

**GET-only 应用与只读凭据是两项独立保障。** 本程序没有写接口；这不等于被盗的 Key 在其他程序中一定无法写。币安和 Bitget 经典的证据不足暂不通过严格凭据门槛，不能用“我们不会调用”替代证明。

## 锚点与资产口径

| 账号 | 已核对路径与字段 | 覆盖与计价 |
| --- | --- | --- |
| 币安 PM | `/papi/v1/account` 的 `actualEquity` | USD、未应用抵押折扣的 PM 账本权益；不代表现货/资金/理财等所有钱包 |
| 币安 PM 明细 | `/papi/v1/balance` | 币种原生余额数组；不能当单一 USD 净权益，也不能跨币种直接相加 |
| Bitget 经典 | `/api/v2/account/all-account-balance` | 每类账户的 `usdtBalance` 数组；文档叫余额汇总，尚非已证明的全账户净权益公式；USDT 不是 USD |
| Bitget UTA | `/api/v3/account/assets` 的 `accountEquity` | USD UTA 权益；`usdtEquity` 是 USDT，`effEquity` 是保证金有效权益，不能互换；其他钱包和理财重叠需核对 |
| Bybit UTA | `/v5/account/wallet-balance?accountType=UNIFIED` 的 `list[].totalEquity` | USD 统一钱包权益；资金账户另查；全账户字段在逐仓模式下不适用 |
| Gate UTA | `/api/v4/unified/accounts` 的 `unified_account_total_equity` | USD 折算权益；单/多币模式包括全仓与逐仓，组合保证金模式只含全仓；余币宝作为保证金时可能重叠 |

这些已核对接口**不构成四家所有钱包完整覆盖的保证**。开发文档中的 Bybit `asset-overview`、Gate `wallet/total_balance` 不在当前已核对可执行集合，继续列为待确认候选。门槛一需要逐账号 UI 总额与逐模块范围验证，而不只比较一个局部账本。

## 合约与理财

- 币安：PM `/papi/v1/um/positionRisk`、`/papi/v1/cm/positionRisk`。活期 `/sapi/v1/simple-earn/flexible/position`，`current=1,size=100`，权重 150；仅探测首批。双币赢、链上产品未接入。
- Bitget 经典：`/api/v2/mix/position/all-position`，逐个查询 `productType=USDT-FUTURES/COIN-FUTURES/USDC-FUTURES`。活期 `/api/v2/earn/savings/assets?periodType=flexible`；结果 `resultList`，`endId` 可用于下一批 `idLessThan`；默认创建时间窗口仅最近三个月，不能认定历史产品全覆盖。
- Bitget UTA：`/api/v3/position/current-position`，逐个查询上述三种 `category`。经典 Savings 文档的 UTA 兼容性没有证实，**不发送试猜的理财请求**。
- Bybit：`/v5/position/list`；linear 必须给 `symbol` 或 `settleCoin`，目前分别查询 USDT/USDC，inverse 单独查询；分页只读取首批。`/v5/earn/position?category=FlexibleSaving` 未记载分页参数；返回可能包含已全部赎回的产品，不把每条都视为当前资产。
- Gate：`/api/v4/earn/uni/lends`，按页接口目前只探测首批。`amount/current_amount/lent_amount/frozen_amount` 有包含关系，不能一律相加。Gate 当前合约读取完整参数范围尚未核对，不进入可执行清单。

## 签名、时间与限流

- 目前只实现 HMAC Key：币安/Bybit 为 SHA256，Bitget 为 SHA256 后 Base64，Gate 为 SHA512；Gate 签名包含 `/api/v4` 前缀及空 GET body 的 SHA512。
- 严格固定官方全球主站；禁重定向，不读取系统代理环境变量。地区站不自动切换。
- 使用本机 UTC 时间，无自行猜测的时间接口或自动时钟修正；需要 Mac 开启系统时间同步。时钟漂移导致鉴权失败时阻塞。
- 探测串行、每个后续请求至少间隔 1 秒；只读预算小。收到 418/429 立即停止该账号剩余请求，不自动重试。
- 每个响应记录实际读取时间。一个批次号不保证数据是原子快照；本阶段不进行组合对账或估算收益。

## 官方来源

### Binance

- [PM 账户、余额与持仓](https://developers.binance.com/en/docs/catalog/advanced-trading-derivatives-trading-portfolio-margin/api/rest-api/account)
- [Key 权限](https://developers.binance.com/en/docs/catalog/core-trading-wallet/api/rest-api/account#get-api-key-permission)
- [Simple Earn](https://developers.binance.com/en/docs/catalog/investment-and-services-simple-earn/api/rest-api/flexible-locked)
- [PM 签名](https://developers.binance.com/en/docs/products/derivatives-trading-portfolio-margin/general-info)

### Bitget

- [经典权限](https://www.bitget.com/legacy-docs/classic/spot/account/Get-Account-Info)
- [UTA 权限](https://www.bitget.com/legacy-docs/uta/account/Get-Account-Info)
- [UTA 权益](https://www.bitget.com/legacy-docs/uta/account/Get-Account)
- [经典余额汇总](https://www.bitget.com/legacy-docs/classic/common/account/All-Account-Balance)
- [经典合约持仓](https://www.bitget.com/docs/catalog/classic-contract-position/classic-contract-position)
- [UTA 持仓](https://www.bitget.com/docs/catalog/trading/position-management)
- [经典 Savings](https://www.bitget.com/docs/catalog/earn-classic-savings/classic-earn-savings)
- [签名](https://www.bitget.com/docs/uta/rest-api)

### Bybit

- [Key 信息](https://bybit-exchange.github.io/docs/v5/user/apikey-info)
- [统一余额](https://bybit-exchange.github.io/docs/v5/account/wallet-balance)
- [持仓](https://bybit-exchange.github.io/docs/v5/position)
- [活期理财](https://bybit-exchange.github.io/docs/v5/finance/earn/easy-onchain/position)
- [签名](https://bybit-exchange.github.io/docs/v5/guide)

### Gate

- [Key 与账号](https://www.gate.com/docs/developers/apiv4/en/account/)
- [统一账户](https://www.gate.com/docs/developers/apiv4/en/unified/)
- [余币宝](https://www.gate.com/docs/developers/apiv4/en/earnuni/)
- [签名](https://www.gate.com/docs/developers/apiv4/en/#api-signature-string-generation)
