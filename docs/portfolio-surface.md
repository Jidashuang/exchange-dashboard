# Portfolio surface

Mode: Operate. Scope: private local generated dashboard. User-pinned reference: CoinStats. Code-led build. Existing document-like diagnostic layout is the rejected anti-reference.

## Direction contract

THESIS: A useful portfolio shows actual account equity and holdings first, not a permission checklist. Reuse familiar CoinStats-style portfolio hierarchy without invented performance or complete-coverage claims.

OWN-WORLD: Light neutral trading-app canvas, white compact panels, orange navigation selection, system UI typography, tabular numerals and disciplined 12–25px spacing. No remote fonts or trackers.

STORY: Read observed USD equity, compare contributing accounts, inspect every account's balance and scope, then filter coin holdings. Connection diagnostics are expandable and secondary. Unknown values remain visibly unavailable.

FIRST VIEWPORT: Fixed-width left navigation, compact top toolbar, large equity panel alongside labeled horizontal account-allocation bars, a single coverage notice, then five account balance panels and a searchable/filterable holdings table. The signature interaction is a one-account filter that exposes source-scoped holdings without altering portfolio arithmetic. Reload explicitly reloads the report, not live exchange data.

FORM: User-pinned CoinStats-like portfolio surface, no concept tournament. seed reference: `fda4f3081ec427a7` (SHA-256 prefix of the actual public CoinStats capture `reports/coinstats-reference.png`; reproducible reference identity, not an invented generator seed). Ambient scene: a user checking balances in a normal-lit workspace; light surfaces support dense financial tables.

FINISH: unreviewed and undocumented is unfinished; this build ends with the finish review, the verdict, DESIGN.md, and every shipping raster carrying its provenance.

## Acceptance checks

- Real observed dollar values visible in the first viewport; partial USD equity subtotal clearly distinguished from complete portfolio net worth.
- No fake P&L/history, USDT peg, double-counted anchors/holdings/Earn, or missing-as-zero conversion.
- Read-query eligibility, Key safety and actual endpoint success are separate.
- Desktop 1440px and mobile 390px render without page overflow; filtering, search, sorting and diagnostics work.
- CSP permits only the exact inline UI script; no external requests. Reports remain private mode 0600.
