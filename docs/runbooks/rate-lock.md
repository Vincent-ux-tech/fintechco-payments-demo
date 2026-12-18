# Runbook: EUR→USD rate lock (pilot)

Code: `payments/locks.py`, `payments/checkout.py` (`settle`).

## Behaviour
- `lock_rate("EURUSD")` locks the current indicative quote for 24 hours.
- `settle(eur, lock_id=...)` posts at the locked rate. The amount is still computed
  by `ledger.post_usd` (multiply, round once, half up), and the receipt shows the
  identical amount.
- `settle(eur, rate)` without a lock is unchanged. Give exactly one of `rate` or `lock_id`.
- Pilot scope: EURUSD only, single-use locks, expiry exclusive (`now >= expires_at`
  is refused).

## Refusals
| Error | Meaning | Customer action |
|---|---|---|
| `LockExpired` | Past `expires_at`; nothing was posted | Request a new quote and lock |
| `LockAlreadyUsed` | The lock already settled a payment | Request a new lock |
| `LockNotFound` | Unknown id, or the service restarted | Request a new lock |
| `UnsupportedLockPair` | Not EURUSD | Not available in the pilot |

A refused or failed settlement never consumes a lock; only a successful one does.

## Known limitations
- **In-memory store.** A service restart drops every lock. Customers holding a lock
  get `LockNotFound` and must re-lock. Do not widen the pilot until storage is durable.
- **FX exposure.** For up to 24 hours we settle at a rate that may have moved against
  us. Finance must set a per-lock and per-day cap before real traffic.
- **Synthetic rates.** `quotes.py` is a fixed table until a real FX provider is wired in.

## Rollback
Locks are opt-in via `lock_id`. Stop passing `lock_id` (use `rate`) and behaviour is
the same as before the feature. Nothing is deployed from a workstation; ship and roll
back through a reviewed PR and CI.
