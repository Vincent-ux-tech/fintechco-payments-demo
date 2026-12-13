# Runbook: 24-hour EUR/USD rate locks

Code: `payments/rate_lock.py` (`RateLockStore`), `payments/checkout.py` (`settle_locked`).

## How it works (what matters at 3 a.m.)

- `lock()` asks the quote source for the current EURUSD rate. It stores a lock
  that is valid for 24 h. Only EURUSD can be locked.
- `consume()` / `settle_locked()` settles **one** payment at the locked rate.
  **It never calls the quote source.**
- An expired lock is refused (`LockExpired`). There is **no fallback** to the
  current rate, by design.
- Locks live **in process memory only**. A restart or redeploy loses every
  outstanding lock.
- Today the quote source is the synthetic table in `payments/quotes.py`, which
  makes no network calls. This runbook covers the time when a real FX provider
  client is plugged in through `RateLockStore(quote_source=...)`.

## If the FX quote service stops responding

Impact: **new locks fail**. Existing locks keep settling normally until they expire.

1. Confirm the provider is down: provider status page, error rate on quote
   calls. Check that `settle_locked` success is unchanged. If settlements are
   failing too, the cause is not the quote service; escalate.
2. **Do not** hard-code a rate, reuse a stale quote, or extend `LOCK_TTL` to
   cover the outage. Any of these breaks the guarantee that the customer gets
   the rate quoted to them.
3. **Do not restart the service to "clear" the problem.** Restarting deletes
   every live lock, and customers holding one will get `UnknownLock`.
4. Known gap: `lock()` sets **no timeout** on the quote call. A hanging
   provider makes lock requests hang too. If request threads pile up, the
   provider client's own timeout is the fix. Raise it with the owning team;
   don't patch it on a host.
5. Tell support that rate locking is temporarily unavailable and that existing
   locks are honoured. Post updates in the incident channel until quotes recover.

## Alerts to set

None of these metrics exist yet. They need instrumentation around `lock()`
and `settle_locked()` first. **Never put the lock id in logs or metric
labels**: it acts as a bearer token.

| Alert | Condition (starting point, tune after a week) | Severity |
|---|---|---|
| Quote source failing | `lock()` error rate > 5 % for 5 min | Page |
| Quote source slow | `lock()` p99 latency > 2 s for 5 min | Page |
| Rejected rate | any `ValueError` from `_checked_rate` (non-string, ≤ 0, NaN) | Page |
| Lock refusal spike | `UnknownLock` > 3× baseline for 10 min (lost locks after a restart, or id probing) | Page |
| Double-use attempts | `LockAlreadyUsed` > 3× baseline for 15 min | Ticket |
| Expiry refusals | `LockExpired` > 3× baseline for 1 h | Ticket |
| Contract breach | any payment where `receipt_usd != posted_usd` | Page |

## Rollback

Nothing ships from a workstation. Rollbacks go through a reviewed PR and CI
like any other change.

1. Open a revert PR for the rate-lock change (`git revert <merge-commit>`),
   get it reviewed, and let CI run `python3 -m unittest -v`.
2. **Revert only the rate-lock changes.** If the receipt rounding fix shipped
   in the same PR, keep it (`payments/receipt.py` and its tests). Otherwise
   receipts go back to `float` rounding and break the accounting contract.
3. Before deploying, remember that the deploy deletes every live lock. The
   store has no way to list them yet, so estimate the count from lock creation
   over the last 24 h. Agree with support on how to handle affected customers
   before you proceed.
4. After deploy, confirm checkout without a lock (`settle`) works and the
   `receipt_usd == posted_usd` check is green.
