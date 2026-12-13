# Runbook: EURUSD rate lock (pilot)

Code: `payments/rate_lock.py`, `checkout.settle_locked`. Owner: Payments team.

## How it works (what matters at 3 a.m.)

- `RateLockStore.lock()` calls `quote_source("EURUSD")` **once**, stores the
  rate string, and the lock is valid for 24 h (strictly before `expires_at`).
- `settle_locked()` calls `store.claim()`. **Settlement does not call the quote
  source.** Existing locks keep settling during a quote outage.
- Locks are **in memory only**. A restart or redeploy deletes every open lock;
  those customers then get `LockNotFound` at settlement.
- The code has **no timeout, retry, fallback rate, or kill switch**. Whatever the
  quote client raises reaches the caller. If the client hangs, `lock()` hangs.

## FX quote service stops responding

Impact: no **new** locks. Settlement of existing locks and plain `settle()` are
not affected by the quote source.

1. **Confirm**: new-lock errors or latency are up, and settlement is still OK.
   Check the provider's status page and whether the provider credentials in the
   runtime environment have expired or been rotated.
2. **Do not restart the service to "clear" it.** A restart wipes every open lock
   and turns a quote outage into a settlement outage.
3. **Do not hard-code or hand-enter a fallback rate.** A lock freezes that rate
   for 24 h, and the ledger posts at that rate.
4. If the client hangs instead of failing: stop offering the lock option at the
   caller (product / front end) until quotes return. There is no flag in this
   service to turn it off.
5. When quotes recover, check that new locks are created and that their rate is
   current. The code does not check how old a quote is.
6. Escalate to the Payments team lead if the outage lasts over 30 min.

## Alerts to set

None of these exist yet. The service emits no metrics or logs, so the lock path
has to be instrumented first.

| Signal | Suggested threshold | Severity |
|---|---|---|
| `lock()` error rate (quote source exceptions) | > 5 % over 5 min | Page |
| `lock()` p99 latency (hanging quote client) | > 2 s over 5 min | Page |
| `LockNotFound` at settlement | Any spike, esp. after deploy/restart | Page |
| Locked rate vs. live quote | > 2 % deviation | Ticket |
| `LockExpired` rate | Trend vs. baseline | Ticket |
| Service restarts | Any while open locks > 0 | Ticket |

Separately, add a timeout to the real quote client so it fails instead of hanging.

## Rollback

Nothing ships from a workstation. Roll back by **reverting the rate-lock PR**
and letting it go through review and CI.

- Revert only the rate-lock change (`rate_lock.py`, `settle_locked`, their tests,
  README section). **Do not revert the receipt fix** (`receipt.py` delegating to
  `post_usd`). It is in the same working tree today. Reverting it brings back the
  float rounding bug, where receipts no longer match the ledger. Keep the two in
  separate PRs so they can be reverted separately.
- Deploying the revert deletes all open locks (in memory). Before deploying,
  agree with Product/Support how affected customers are told and settled at the
  current quote.
- After rollback: `python3 -m unittest -v` is green in CI, and plain `settle()`
  still posts with `receipt_usd == posted_usd`.
