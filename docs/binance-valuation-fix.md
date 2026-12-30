# Binance valuation correction — 2026-12-16

## Root cause

A partially priced spot-book subtotal was rendered in the account's primary amount. Most actual assets were not priced because all accounts shared the latest Bybit price map; Binance-specific WBETH/BNSOL quotes and actual cross-market paths were absent. The spot coverage denominator incorrectly included Earn holdings. Later spot-caption assignment erased the previously appended Earn subtotal.

## Change

- Catalogued public Binance `GET /api/v3/ticker/price` with official REST documentation. Public quote requests contain no Key, signature or timestamp; account permission verification still precedes the run. Rate limits stop all subsequent requests; a private endpoint denial does not prevent a public quote read.
- Parse only whitelisted positive Decimal symbol/price fields. Invalid symbols, floats/nonfinite values and duplicate/ambiguous symbols are not used. No raw exchange response persistence.
- Keep a separate price book per exchange, prefer its own quotes regardless of another venue's newer timestamp, and expose valuation provenance.
- Price WBETH/BNSOL only using actual traded direct quotes or two-hop quotes through ETH/SOL/BTC/BNB/USDC. Do not assume a redemption ratio, stablecoin peg or `LD` underlying mapping.
- Spot and Earn each have their own coverage denominator. Incomplete spot valuation is never the account's primary balance. Earn figures survive the spot caption. Unknown total stays visibly unverified.
- Binance `LD…` rows retain native quantities, explicitly unconverted and not double-counted into Earn estimates.

## Verification

Three new synthetic regression tests failed before the changes (partial spot amount, cross-venue overwrite, missing wrapper cross-price support), then passed. Added two public-price transport/schema tests. Full `bash scripts/verify.sh`: 187 passing tests, Ruff lint/format and packaged CLI checks pass.

Actual Binance run (local Binance probe run, Tokyo 18:18:19): Standard spot, flexible Earn and public quotes returned; PM remained 401/-2015, so the CLI correctly exited 4 rather than claiming full success. The final dashboard uses the actual direct WBETHUSDT and BNSOLUSDT quotes in this run; cross-path behavior is independently tested with synthetic values.

Real browser check: Binance filter displays 30 records; WBETH search shows a priced Earn WBETH record and an unpriced LDWBETH wallet record, not two additive valued holdings. Card contains independent spot 4/17 and Earn 13/13 coverage. Mobile width 383/383, no page overflow. Evidence retained as a local private desktop capture (mode 0600, ignored by Git). No external write, Key edit, trade, transfer or withdrawal occurred.

## Remaining boundaries

The whole Binance total is still not reconciled. LD records are deliberately not automatically mapped; other wallets, PM scope and complete product coverage are not certified. Valuations are indicative USDT market quotes, not USD net equity or redemption guarantees. No spontaneous background synchronization was added.
