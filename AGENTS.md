# Exchange dashboard — phase 0

- Scope: local, single-user, read-only coverage probes for five main accounts. No subaccounts.
- The user authorized continuing with a local dashboard of existing probe evidence while account checks are pending. Production portfolio synchronization, aggregate valuation, and snapshots still require confirmed coverage and reconciliation.
- Never implement or call orders, cancellation, transfer, withdrawal, Earn subscription or redemption endpoints. Only catalogued, documented GET endpoints can be executed, plus one user-approved (2026-12-16) read-only Binance balance query `POST /sapi/v1/asset/get-funding-asset` strictly allowlisted in `require_catalogued`.
- Do not ask for or display credentials. Store them only in the macOS Keychain. Never pass secrets as CLI arguments, use environment variables for them, write them to files, or put them in logs/test fixtures.
- Network requires explicit `--live`; offline planning and tests never access an exchange or Keychain. Verify Key permissions before fetching account data. Unknown or write-enabled permissions block that account, except two user-approved (2026-12-16) explicit GET-only policies: (1) `--allow-unverified-earn-readonly`: Binance/classic Bitget may execute only catalogued GET queries when all known flags/codes are read-only and ONLY Earn-write proof is unavailable; (2) `--allow-write-key-readonly`: Bitget UTA `read_and_write` keys without `withdraw` permission may execute only catalogued GET queries. Both record `read_only_queries`, not `read_only`; never allow withdrawal-enabled keys or unknown schemas.
- Never infer account mode or anchor coverage from a successful HTTP response. Record uncertainty and require manual comparison with the exchange UI.
- Amounts use Decimal; UTC timestamps in storage, Asia/Tokyo in reports. Missing/failed responses must not become zero balances.
- Reports are private local artifacts, mode 0600, no raw responses. Do not overwrite an existing report; create a new run directory.
- Tests contain explicitly synthetic data only until the user supplies real locally captured, redacted samples. Mock tests do not prove real API coverage.
- Launch via `uv run --no-editable`; hidden editable .pth files are skipped by this host's Python. Do not change global Python or filesystem flags to work around this. Source cache keys must include backend Python files.
- Full offline verification: `bash scripts/verify.sh` (includes actual CLI help/version startup).
- Verification: `uv run --no-editable --extra dev ruff check .`, `uv run --no-editable --extra dev ruff format --check .`, and `uv run --no-editable --extra dev pytest`.
- Acceptance: passing tests is not completion. After any change to fetching, valuation, aggregation or displayed amounts, follow `docs/ACCEPTANCE.md` and run `scripts/reconcile.py`. Never say "完成/done" unless all five accounts PASS against numbers the user read from the exchange web UI; otherwise report "未通过" or "等待对账".
