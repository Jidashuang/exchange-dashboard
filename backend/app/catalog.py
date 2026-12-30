"""Only official-documentation-verified GET endpoints may enter this catalog."""

from dataclasses import dataclass

from app.config import Account
from app.models import ProbeError


@dataclass(frozen=True)
class Endpoint:
    name: str
    exchange: str
    modes: tuple[str, ...]
    kind: str
    host: str
    path: str
    params: tuple[tuple[str, str], ...] = ()
    docs: str = ""
    scope: str = "Scope requires live verification and manual exchange UI comparison."
    numeric_fields: tuple[str, ...] = ()
    paginated: bool = False
    method: str = "GET"


# Public documentation checked 2026-12-16. This is not a live availability guarantee.
BINANCE_PM = "https://developers.binance.com/en/docs/catalog/advanced-trading-derivatives-trading-portfolio-margin/api/rest-api/account"
BINANCE_KEYS = "https://developers.binance.com/en/docs/catalog/core-trading-wallet/api/rest-api/account#get-api-key-permission"
BINANCE_EARN = "https://developers.binance.com/en/docs/catalog/investment-and-services-simple-earn/api/rest-api/flexible-locked"
BINANCE_WALLET = "https://developers.binance.com/docs/wallet/asset/query-user-wallet-balance"
BINANCE_FUNDING = "https://developers.binance.com/docs/wallet/asset/funding-wallet"
BINANCE_UM = "https://developers.binance.com/docs/derivatives/usds-margined-futures/account/rest-api/Account-Information-V3"
BINANCE_UM_POS = "https://developers.binance.com/docs/derivatives/usds-margined-futures/trade/rest-api/Position-Information-V2"
BINANCE_CM = "https://developers.binance.com/docs/derivatives/coin-margined-futures/account/rest-api/Account-Information"
BINANCE_CM_POS = "https://developers.binance.com/docs/derivatives/coin-margined-futures/trade/rest-api/Position-Information"
BINANCE_MARGIN = (
    "https://developers.binance.com/docs/margin_trading/account/Query-Cross-Margin-Account-Details"
)
BITGET_ROOT = "https://www.bitget.com/legacy-docs/"
BITGET_POSITION = (
    "https://www.bitget.com/docs/catalog/classic-contract-position/classic-contract-position"
)
BITGET_SAVINGS = "https://www.bitget.com/docs/catalog/earn-classic-savings/classic-earn-savings"
BITGET_EARN_ACCOUNT = "https://www.bitget.com/api-doc/earn/account/Earn-Assets"
BITGET_UTA_EARN = "https://www.bitget.com/api-doc/spot/earn/Earn-Intro"
BITGET_SPOT = "https://www.bitget.com/docs/catalog/spot-account/spot-account"
BITGET_TICKERS = "https://www.bitget.com/docs/catalog/spot-market/spot-market"
BITGET_UTA_FUNDING = "https://www.bitget.com/docs/uta/rest-api"
BYBIT_ROOT = "https://bybit-exchange.github.io/docs/v5/"
GATE_ROOT = "https://www.gate.com/docs/developers/apiv4/en/"
IBKR_FLEX_DOCS = (
    "https://www.ibkrguides.com/clientportal/performanceandstatements/flex-web-service.htm"
)

ENDPOINTS: tuple[Endpoint, ...] = (
    Endpoint(
        "permissions",
        "binance",
        ("unified",),
        "permissions",
        "api.binance.com",
        "/sapi/v1/account/apiRestrictions",
        docs=BINANCE_KEYS,
        scope="Trade/withdraw flags only; strict Earn-write proof remains incomplete.",
    ),
    Endpoint(
        "wallet_overview",
        "binance",
        ("unified",),
        "balances",
        "api.binance.com",
        "/sapi/v1/asset/wallet/balance",
        (("quoteAsset", "USDT"),),
        docs=BINANCE_WALLET,
        scope="Official multi-wallet USDT valuation summary across active Binance wallets.",
    ),
    Endpoint(
        "funding_assets",
        "binance",
        ("unified",),
        "balances",
        "api.binance.com",
        "/sapi/v1/asset/get-funding-asset",
        (("needBtcValuation", "true"),),
        docs=BINANCE_FUNDING,
        scope=(
            "Binance Funding Wallet per-asset balances including US stocks (EQ_*/bStocks); "
            "user-approved read-only POST query."
        ),
        method="POST",
    ),
    Endpoint(
        "spot_balances",
        "binance",
        ("unified",),
        "balances",
        "api.binance.com",
        "/api/v3/account",
        (("omitZeroBalances", "true"),),
        docs="https://github.com/binance/binance-spot-api-docs/blob/master/rest-api.md#account-information-user_data",
        scope="Standard spot account: free + locked per coin; not PM, futures or Earn.",
    ),
    Endpoint(
        "cross_margin",
        "binance",
        ("unified",),
        "balances",
        "api.binance.com",
        "/sapi/v1/margin/account",
        docs=BINANCE_MARGIN,
        numeric_fields=("totalCollateralValueInUSDT", "totalNetAssetOfBtc"),
        scope="Standard cross-margin balances and liabilities.",
    ),
    Endpoint(
        "um_account",
        "binance",
        ("unified",),
        "balances",
        "fapi.binance.com",
        "/fapi/v3/account",
        docs=BINANCE_UM,
        numeric_fields=("totalMarginBalance", "totalWalletBalance", "totalUnrealizedProfit"),
        scope="Standard USD-M futures account margin balance, wallet balance and unrealized PnL.",
    ),
    Endpoint(
        "fapi_um_positions",
        "binance",
        ("unified",),
        "positions",
        "fapi.binance.com",
        "/fapi/v2/positionRisk",
        docs=BINANCE_UM_POS,
        scope="Standard USD-M futures active positions with leverage and margin mode.",
    ),
    Endpoint(
        "cm_account",
        "binance",
        ("unified",),
        "balances",
        "dapi.binance.com",
        "/dapi/v1/account",
        docs=BINANCE_CM,
        scope="Standard COIN-M futures account per-asset margin balances.",
    ),
    Endpoint(
        "dapi_cm_positions",
        "binance",
        ("unified",),
        "positions",
        "dapi.binance.com",
        "/dapi/v1/positionRisk",
        docs=BINANCE_CM_POS,
        scope="Standard COIN-M futures active positions.",
    ),
    Endpoint(
        "pm_equity",
        "binance",
        ("unified",),
        "anchor",
        "papi.binance.com",
        "/papi/v1/account",
        docs=BINANCE_PM,
        numeric_fields=("actualEquity", "accountEquity"),
        scope="actualEquity is USD PM equity without collateral rate, not all wallets/Earn.",
    ),
    Endpoint(
        "pm_balances",
        "binance",
        ("unified",),
        "balances",
        "papi.binance.com",
        "/papi/v1/balance",
        docs=BINANCE_PM,
        scope="Per-coin PM book; not one USD net total.",
    ),
    Endpoint(
        "um_positions",
        "binance",
        ("unified",),
        "positions",
        "papi.binance.com",
        "/papi/v1/um/positionRisk",
        docs=BINANCE_PM,
    ),
    Endpoint(
        "cm_positions",
        "binance",
        ("unified",),
        "positions",
        "papi.binance.com",
        "/papi/v1/cm/positionRisk",
        docs=BINANCE_PM,
    ),
    Endpoint(
        "flexible_earn",
        "binance",
        ("unified",),
        "earn",
        "api.binance.com",
        "/sapi/v1/simple-earn/flexible/position",
        (("current", "1"), ("size", "100")),
        docs=BINANCE_EARN,
        paginated=True,
        scope="Flexible positions, page 1 only; weight 150.",
    ),
    Endpoint(
        "locked_earn",
        "binance",
        ("unified",),
        "earn",
        "api.binance.com",
        "/sapi/v1/simple-earn/locked/position",
        (("current", "1"), ("size", "100")),
        docs=BINANCE_EARN,
        paginated=True,
        scope="Locked Simple Earn positions, page 1 only.",
    ),
    Endpoint(
        "spot_prices",
        "binance",
        ("unified",),
        "prices",
        "api.binance.com",
        "/api/v3/ticker/24hr",
        docs="https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints#24hr-ticker-price-change-statistics",
        scope=(
            "Public spot 24hr price and change% ticker; "
            "actual direct or two-hop USDT conversion, never a peg."
        ),
    ),
    Endpoint(
        "permissions",
        "bitget",
        ("classic",),
        "permissions",
        "api.bitget.com",
        "/api/v2/spot/account/info",
        docs=BITGET_ROOT + "classic/spot/account/Get-Account-Info",
        scope="Classic authorities do not prove global/Earn read-only capability.",
    ),
    Endpoint(
        "classic_overview",
        "bitget",
        ("classic",),
        "anchor",
        "api.bitget.com",
        "/api/v2/account/all-account-balance",
        docs=BITGET_ROOT + "classic/common/account/All-Account-Balance",
        scope="Array of accountType/usdtBalance; not a proven USD net-equity formula.",
    ),
    Endpoint(
        "classic_spot_assets",
        "bitget",
        ("classic",),
        "balances",
        "api.bitget.com",
        "/api/v2/spot/account/assets",
        docs=BITGET_SPOT,
        scope="Classic spot per-coin balances (available, frozen, locked).",
    ),
    Endpoint(
        "flexible_earn",
        "bitget",
        ("classic",),
        "earn",
        "api.bitget.com",
        "/api/v2/earn/savings/assets",
        (("periodType", "flexible"), ("limit", "100")),
        docs=BITGET_SAVINGS,
        paginated=True,
        scope=(
            "Classic Savings only; default creation-time window is last 3 months; first batch only."
        ),
    ),
    Endpoint(
        "permissions",
        "bitget",
        ("unified",),
        "permissions",
        "api.bitget.com",
        "/api/v3/account/info",
        docs=BITGET_ROOT + "uta/account/Get-Account-Info",
        scope="Require global permType=readonly; main-account mode still needs UI verification.",
    ),
    Endpoint(
        "uta_equity",
        "bitget",
        ("unified",),
        "anchor",
        "api.bitget.com",
        "/api/v3/account/assets",
        docs=BITGET_ROOT + "uta/account/Get-Account",
        numeric_fields=("accountEquity", "usdtEquity"),
        scope=(
            "accountEquity USD, usdtEquity USDT; UTA book; other wallets/Earn overlap unverified."
        ),
    ),
    Endpoint(
        "uta_funding_assets",
        "bitget",
        ("unified",),
        "balances",
        "api.bitget.com",
        "/api/v3/account/funding-assets",
        docs=BITGET_UTA_FUNDING,
        scope="UTA Funding wallet per-coin balances (requires uta_mgt read).",
    ),
    Endpoint(
        "earn_account_assets",
        "bitget",
        ("classic",),
        "earn",
        "api.bitget.com",
        "/api/v2/earn/account/assets",
        docs=BITGET_EARN_ACCOUNT,
        scope="Classic Bitget Earn per-coin asset overview (UTA rejects v2 with 40085).",
    ),
    Endpoint(
        "uta_earn_savings_flexible",
        "bitget",
        ("unified",),
        "earn",
        "api.bitget.com",
        "/api/v3/earn/savings/assets",
        (("periodType", "flexible"), ("limit", "100")),
        docs=BITGET_UTA_EARN,
        paginated=True,
        scope="UTA Simple Earn flexible positions; Dual Investment is not exposed by Bitget REST.",
    ),
    Endpoint(
        "uta_earn_savings_fixed",
        "bitget",
        ("unified",),
        "earn",
        "api.bitget.com",
        "/api/v3/earn/savings/assets",
        (("periodType", "fixed"), ("limit", "100")),
        docs=BITGET_UTA_EARN,
        paginated=True,
        scope="UTA Simple Earn fixed-term positions; first batch only.",
    ),
    Endpoint(
        "uta_earn_elite",
        "bitget",
        ("unified",),
        "earn",
        "api.bitget.com",
        "/api/v3/earn/elite-assets",
        docs=BITGET_UTA_EARN,
        scope="UTA On-chain Elite Earn positions.",
    ),
    Endpoint(
        "uta_earn_savings_account",
        "bitget",
        ("unified",),
        "anchor",
        "api.bitget.com",
        "/api/v3/earn/savings/account",
        docs=BITGET_UTA_EARN,
        numeric_fields=("usdtAmount", "btcAmount"),
        scope="UTA Simple Earn total subscribed valuation in USDT/BTC.",
    ),
    Endpoint(
        "uta_earn_sharkfin_account",
        "bitget",
        ("unified",),
        "anchor",
        "api.bitget.com",
        "/api/v3/earn/sharkfin/account",
        docs=BITGET_UTA_EARN,
        numeric_fields=("usdtSubscribeAmount", "btcSubscribeAmount"),
        scope="UTA SharkFin subscribed total in USDT/BTC.",
    ),
    Endpoint(
        "uta_earn_cashplus",
        "bitget",
        ("unified",),
        "anchor",
        "api.bitget.com",
        "/api/v3/earn/cashplus/positions",
        docs=BITGET_UTA_EARN,
        numeric_fields=("balance",),
        scope="UTA Cash+ holding converted to USD.",
    ),
    Endpoint(
        "spot_prices",
        "bitget",
        ("classic", "unified"),
        "prices",
        "api.bitget.com",
        "/api/v2/spot/market/tickers",
        docs=BITGET_TICKERS,
        scope="Public Bitget spot lastPr quotes.",
    ),
    Endpoint(
        "permissions",
        "bybit",
        ("unified",),
        "permissions",
        "api.bybit.com",
        "/v5/user/query-api",
        docs=BYBIT_ROOT + "user/apikey-info",
        scope="Global readOnly=1; main-account and UTA flags required.",
    ),
    Endpoint(
        "unified_wallet",
        "bybit",
        ("unified",),
        "anchor",
        "api.bybit.com",
        "/v5/account/wallet-balance",
        (("accountType", "UNIFIED"),),
        docs=BYBIT_ROOT + "account/wallet-balance",
        numeric_fields=("list.0.totalEquity",),
        scope=(
            "USD unified-wallet equity only; account-wide fields inapplicable to isolated margin."
        ),
    ),
    Endpoint(
        "linear_usdt_positions",
        "bybit",
        ("unified",),
        "positions",
        "api.bybit.com",
        "/v5/position/list",
        (("category", "linear"), ("settleCoin", "USDT"), ("limit", "200")),
        docs=BYBIT_ROOT + "position",
        paginated=True,
        scope="USDT linear positions, first page only.",
    ),
    Endpoint(
        "linear_usdc_positions",
        "bybit",
        ("unified",),
        "positions",
        "api.bybit.com",
        "/v5/position/list",
        (("category", "linear"), ("settleCoin", "USDC"), ("limit", "200")),
        docs=BYBIT_ROOT + "position",
        paginated=True,
        scope="USDC linear positions, first page only.",
    ),
    Endpoint(
        "inverse_positions",
        "bybit",
        ("unified",),
        "positions",
        "api.bybit.com",
        "/v5/position/list",
        (("category", "inverse"), ("limit", "200")),
        docs=BYBIT_ROOT + "position",
        paginated=True,
        scope="Inverse positions, first page only.",
    ),
    Endpoint(
        "flexible_earn",
        "bybit",
        ("unified",),
        "earn",
        "api.bybit.com",
        "/v5/earn/position",
        (("category", "FlexibleSaving"),),
        docs=BYBIT_ROOT + "finance/earn/easy-onchain/position",
        scope="Flexible Saving, including fully redeemed records; Earn permission required.",
    ),
    Endpoint(
        "onchain_earn",
        "bybit",
        ("unified",),
        "earn",
        "api.bybit.com",
        "/v5/earn/position",
        (("category", "OnChain"),),
        docs=BYBIT_ROOT + "finance/earn/easy-onchain/position",
        scope="On-Chain Earn staked positions; Earn permission required.",
    ),
    Endpoint(
        "funding_wallet",
        "bybit",
        ("unified",),
        "balances",
        "api.bybit.com",
        "/v5/asset/transfer/query-account-coins-balance",
        (("accountType", "FUND"),),
        docs=BYBIT_ROOT + "asset/balance/all-balance",
        scope="Bybit Funding account coin balances (read-only GET).",
    ),
    Endpoint(
        "spot_prices",
        "bybit",
        ("unified",),
        "prices",
        "api.bybit.com",
        "/v5/market/tickers",
        (("category", "spot"),),
        docs=BYBIT_ROOT + "market/tickers",
        scope="Public spot lastPrice: USDT quotes, indicative cross-exchange valuation only.",
    ),
    Endpoint(
        "permissions",
        "gate",
        ("unified",),
        "permissions",
        "api.gateio.ws",
        "/api/v4/account/main_keys",
        docs=GATE_ROOT + "account/",
        scope=(
            "Documented candidate; readonly access/key schema ambiguous; "
            "require exact current-key match."
        ),
    ),
    Endpoint(
        "unified_equity",
        "gate",
        ("unified",),
        "anchor",
        "api.gateio.ws",
        "/api/v4/unified/accounts",
        docs=GATE_ROOT + "unified/",
        numeric_fields=("unified_account_total_equity",),
        scope=(
            "USD unified equity; portfolio mode cross only; "
            "Earn-as-margin overlap requires checking."
        ),
    ),
    Endpoint(
        "wallet_total",
        "gate",
        ("unified",),
        "balances",
        "api.gateio.ws",
        "/api/v4/wallet/total_balance",
        (("currency", "USDT"),),
        docs=GATE_ROOT + "wallet/",
        numeric_fields=("total.amount",),
        scope="Gate multi-account total balance and per-wallet USDT breakdown.",
    ),
    Endpoint(
        "spot_balances",
        "gate",
        ("unified",),
        "balances",
        "api.gateio.ws",
        "/api/v4/spot/accounts",
        docs=GATE_ROOT + "spot/",
        scope="Gate spot per-coin available and locked balances.",
    ),
    Endpoint(
        "usdt_futures_positions",
        "gate",
        ("unified",),
        "positions",
        "api.gateio.ws",
        "/api/v4/futures/usdt/positions",
        docs=GATE_ROOT + "futures/",
        scope="Gate USDT-settled perpetual futures positions.",
    ),
    Endpoint(
        "flexible_earn",
        "gate",
        ("unified",),
        "earn",
        "api.gateio.ws",
        "/api/v4/earn/uni/lends",
        (("page", "1"), ("limit", "100")),
        docs=GATE_ROOT + "earnuni/",
        paginated=True,
        scope=(
            "Flexible lending page 1; related amount components must not be added indiscriminately."
        ),
    ),
    Endpoint(
        "spot_prices",
        "gate",
        ("unified",),
        "prices",
        "api.gateio.ws",
        "/api/v4/spot/tickers",
        docs=GATE_ROOT + "spot/",
        scope="Public Gate spot last price quotes.",
    ),
    *(
        Endpoint(
            f"classic_{category.lower()}_positions",
            "bitget",
            ("classic",),
            "positions",
            "api.bitget.com",
            "/api/v2/mix/position/all-position",
            (("productType", category),),
            docs=BITGET_POSITION,
            scope=f"Classic {category} only.",
        )
        for category in ("USDT-FUTURES", "COIN-FUTURES", "USDC-FUTURES")
    ),
    *(
        Endpoint(
            f"uta_{category.lower()}_positions",
            "bitget",
            ("unified",),
            "positions",
            "api.bitget.com",
            "/api/v3/position/current-position",
            (("category", category),),
            docs="https://www.bitget.com/docs/catalog/trading/position-management",
            scope=f"UTA {category} only; needs UTA-trade read permission.",
        )
        for category in ("USDT-FUTURES", "COIN-FUTURES", "USDC-FUTURES")
    ),
    Endpoint(
        "permissions",
        "ibkr",
        ("flex",),
        "permissions",
        "ndcdyn.interactivebrokers.com",
        "/AccountManagement/FlexWebService/SendRequest",
        docs=IBKR_FLEX_DOCS,
        scope=(
            "IBKR Flex Web Service v3 SendRequest; "
            "read-only reporting token with zero trade/withdrawal capability."
        ),
    ),
    Endpoint(
        "flex_statement",
        "ibkr",
        ("flex",),
        "anchor",
        "ndcdyn.interactivebrokers.com",
        "/AccountManagement/FlexWebService/GetStatement",
        docs=IBKR_FLEX_DOCS,
        scope=(
            "IBKR Activity Flex XML statement "
            "(EquitySummaryByReportDateInBase, CashReport, OpenPositions); EOD settlement data."
        ),
    ),
)


def for_account(account: Account) -> tuple[Endpoint, ...]:
    return tuple(
        endpoint
        for endpoint in ENDPOINTS
        if endpoint.exchange == account.exchange and account.mode in endpoint.modes
    )


def require_catalogued(account: Account, endpoint: Endpoint) -> None:
    if endpoint not in for_account(account):
        raise ProbeError("endpoint_not_allowlisted")
    if endpoint.kind not in {
        "permissions",
        "anchor",
        "balances",
        "positions",
        "earn",
        "liabilities",
        "prices",
    }:
        raise ProbeError("unsupported_endpoint_kind")
    if endpoint.method == "POST":
        if (endpoint.exchange, endpoint.path) != ("binance", "/sapi/v1/asset/get-funding-asset"):
            raise ProbeError("unsupported_http_method")
    elif endpoint.method != "GET":
        raise ProbeError("unsupported_http_method")
    if not endpoint.docs.startswith("https://"):
        raise ProbeError("endpoint_documentation_missing")
