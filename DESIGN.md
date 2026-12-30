# Portfolio design system

Derived from the implemented local HTML surface (`backend/app/portfolio_ui.py` & `backend/app/dashboard.py`). Platform: web. Direction: CoinStats-inspired asset-first dark-first portfolio workbench, upgraded per user approval on 2026-12-30 with obsidian dark default + crisp light mode toggle. No external CDN fonts, icons, scripts, or trackers.

## Visual system

- **Dark default (`data-theme="dark"`)**: Obsidian canvas `#0b0e14`, graphite panels `#12161f`, hover elevation `#171c28`, inset `#080a0f`, primary ink `#f2f4f8`, readable secondary `#98a2b3` (~6.7:1 on `#12161f`), subtle hairline borders `rgba(255,255,255,0.08)` / `0.15`.
- **Light mode (`data-theme="light"`)**: Neutral canvas `#f4f6f9`, white panels `#ffffff`, inset `#eef1f6`, primary ink `#111827`, secondary `#4b5563`, hairline borders `rgba(15,23,42,0.085)`.
- **Accents & semantics**: Brand amber-orange `#ff9332` (`#c94e00` on light), gains emerald `#16c784` (`#0c7d50` light), losses coral `#f04f58` (`#b4232c` light), warning amber `#f5a623`. Wallet bucket bars: futures `#3b82f6`, earn `#16c784`, funding/spot `#8b5cf6`, strategies/options/other `#ff9332`.
- **Typography**: System UI sans-serif with CJK fallbacks; `tabular-nums` on every financial figure, table cell, and chart readout; `-webkit-font-smoothing: antialiased`. Hero equity `38px` (`32px` mobile), section titles `15px`, account amounts `19px`, table text `12px`, footnotes `11px`.
- **Icons & controls**: Consistent 1.7px stroke inline SVGs for navigation, theme toggle, privacy mask, refresh, sorting, status, disclosure chevrons, and boundary info. Zero emoji or Unicode icon substitutes. Browser surfaces (`::selection`, `caret-color`, custom scrollbars, `:focus-visible`) themed from tokens.

## Information hierarchy

1. **Compact command topbar**: Brand mark, sync status dot + timestamp, popover boundary explanation (`口径说明`), privacy mask toggle (`隐藏金额`, masks amounts while keeping shares), dark/light toggle (persisted in `localStorage`), and live refresh trigger with elapsed timer and inline error banner.
2. **Segmented view tabs & 24h movers**: `总览 / 币种持仓 / 合约风控 / 连接详情`, paired with top 24h movers chips (non-LD, non-stablecoin holdings `>= 10 USDT`) when 24h change evidence exists.
3. **Hero grid**:
   - Left: Disjoint USDT portfolio reference total (plus separate non-mixed USD wallet anchor when present), honest interval delta badge (only computed between matching coverage counts), and interactive inline SVG net-worth area chart (`24H / 7D / 30D / ALL`) backed strictly by real local `reports/*/report.json` snapshots via `.timeseries_cache.json`. Solid line = full coverage; dashed segment = partial coverage; hover crosshair shows exact Tokyo time, USDT total, and `X/5` coverage.
   - Right: Three-dimension interactive SVG donut chart (`按币种 / 按位置 / 按交易所`) with hover/focus arc highlighting and collapsible accessible data table.
4. **Five interactive exchange cards**: Brand badge, share `%`, disjoint USDT total, 5px wallet-composition micro-bar (futures / earn / funding & spot / other), collapsible wallet breakdown, and separate read/GET-only status. Clicking a card filters both positions and holdings simultaneously.
5. **Derivatives risk & hedge-netting table**: Summary strip (`多头名义 / 空头名义 / 净敞口 / 合计未实现`), default-on `合并同标的多空锁仓` toggle aggregating same-account/symbol dual legs into net delta + net ROE% + closest liquidation safety bar, with click-to-expand individual long/short legs.
6. **CoinStats-style holdings table**: Asset badge (semantic colors differentiating BTC/ETH/BNB/SOL, stablecoins, staking wrappers, `EQ_*` equities, `OP_*` options, and `LD*` receipts), reference price, 24h change%, quantity, reference value, and portfolio weight% bar. Includes `同名币种加总`, `隐藏小额 (<1)`, and `隐藏 LD 凭证` toggles. Clicking any row opens a clean inset provenance drawer with cross-exchange breakdown and exact API evidence.
7. **Collapsible diagnostics**: Connection, permission, and coverage details kept subordinate.

## Security, data integrity, and responsive rules

- `reports/dashboard.html` and `reports/.timeseries_cache.json` are generated atomically with mode `0600` (symlinks refused) and strict CSP matching the single inline script's exact SHA-256 hash. Zero external requests.
- `Decimal` arithmetic on backend; `BigInt` 18-decimal fixed-point arithmetic on frontend. Missing/failed readings are never zeroed; newer failures immediately stop carry-forward in historical curves; USD and USDT are never equated or mixed.
- Responsive breakpoints (`1180px`, `920px`, `640px`): account grid collapses `5 -> 3 -> 2` columns; hero collapses `2 -> 1`; tables scroll strictly inside `.table-scroll` with zero page-level horizontal overflow.
- Respects `prefers-reduced-motion`. Local loopback server redirects `/` and `/index.html` via `302` to `/dashboard` while keeping `/report.json` and unknown paths at `404`.
