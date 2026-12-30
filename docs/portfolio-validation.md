# Portfolio validation — 2026-12-16

Scope: private local portfolio surface, catalogued GET exchange reads, no credential edits/trading/transfer/withdrawal/Earn writes/publishing. The user-approved limited policy applies only to two known Earn-proof gaps; known writes and unknown schemas remain refused.

## Root causes resolved

1. A diagnostic report was presented as the portfolio UI, and numeric asset fields were never used in a meaningful holdings surface.
2. Unverifiable Earn-write permissions in Binance/classic Bitget were shown as if read access was denied. The explicit approved policy records `read_only_queries`, not a global-readonly claim.
3. Binance was queried only through PM. PM-domain `401/-2015` previously stopped unrelated standard spot/SAPI requests. Standard spot and flexible Earn now actually return data; a denied host is skipped, and rate limits still stop the whole account.
4. Old reports contained almost no coin quantities. Schema 2 preserves only whitelisted numeric holdings evidence with source/scope/provenance, never full private responses.

## Actual reads

- **run #1** (four-account run, Tokyo 16:55:46): Binance PM refused; Bitget-1 classification/Savings/positions responded; Bitget-2 Key unsafe; Bybit wallet/Earn responded. CLI exit 3 (partial coverage, not business success).
- **run #2** (Binance run, Tokyo 17:07:26): Binance standard spot and flexible Earn responded. PM still `401/-2015`. Initial quote endpoint guard failed `unsupported_endpoint_kind`, caught by real validation and fixed. CLI exit 4.
- **run #3** (Bybit run, Tokyo 17:09:12): Bybit wallet/Earn and public spot quotes responded; CLI exit 0, still not reconciled coverage.
- Gate was not rerun; the old `403 FORBIDDEN` attempt stays a marked historical record. No old successful balance is substituted for a newer failure.

## User-visible result

40 source-scoped holdings records across 3 reading accounts. Known current zero-principal redeemed Earn records omitted. Actual USD wallet equity remains small and explicitly limited to one returned anchor; it is not displayed as complete portfolio net worth. Bitget-1 account classifications remain separate; largest classification amount is labeled, not presumed a total. Public Bybit spot quotes provide labeled USDT reference estimates for 14/18 Earn records. Unknown quotes stay blank; LD receipts are not guessed into underlying coins. Wallets, Earn and alternative denominations are not double-counted.

## Verification

- `bash scripts/verify.sh`: Ruff checks and formatting, packaged CLI smoke, 182 tests pass.
- Browser check: 40 holding rows; Bybit filter gives 9; BTC search within Bybit gives 2; quantity sort sets ascending; diagnostics expands.
- First mobile pass exposed page width 766 vs client383. Fixed grid item min-width; final desktop1433/1433 and mobile383/383, both fit.
- Final first-viewport images: `reports/portfolio-final-desktop.jpg`, `reports/portfolio-final-mobile.jpg`; compact review previews alongside. These are real private render captures, not generated artwork. Public CoinStats reference capture is `reports/coinstats-reference.png`.

## Finish review and post-fix proof

Initial independent visual review requested denser first view, readable account annotations, SVG sort controls and corroborated reference provenance. Those were fixed. The reference identity is `fda4f3081ec427a7`, SHA-256 prefix of the actual public CoinStats capture, not a synthetic design seed. Desktop first holding row is at y911.80–973.80 in the 1000px viewport. Mobile first two balance cards start at y719.59 in the 844px viewport, so their primary numbers are visible; width383/383, no page overflow. Mobile comparison defaults collapsed; category and coverage explanations are on demand. Final screenshots were recaptured after these changes, and the builder inspected them. Verdict: accepted for this local, coverage-limited milestone; not a complete/reconciled production portfolio.

The first temporary loopback preview was stopped at its 10-minute background timeout; no app failure was claimed. It was restarted for final verification. Guard checks: `/dashboard`200; `/`, `/report.json` and query/path variants404. After UI verification the preview is stopped; the private standalone HTML remains usable.

## Remaining boundaries

Not realtime; reload reloads an already generated report. No historical P&L curve, funding-wallet full coverage, fixed/locked Earn exhaustive inventory or reconciliation to exchange web UI. Binance PM still refused and derivatives were skipped on that host. Bitget-2's current Key is API-reported writable; no bypass or Key change attempted. USDT is never assumed equal to USD. Quote estimates are not redemption or execution values. Finishing UI does not certify a complete account balance.
