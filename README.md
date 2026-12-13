# Cross-border payments

A small, synthetic EUR to USD payment service. Upstream validation provides positive
base-ten strings. Rates are USD per EUR and are fixed for the transaction.
Amounts are below EUR 1 million with up to two decimals. Rates are below 100
with up to six decimals. No fees or partial refunds in this exercise.

## Accounting contract

* Multiply the amount by the quoted rate. Round once to US cents.
* At half a cent, round up. The ledger posting is authoritative.
* Any customer-facing USD amount for the same payment must match the posting
  exactly, including two digits after the decimal point.

## Rate lock (pilot)

A customer can lock the EURUSD quote for 24 hours (`payments/rate_lock.py`).
`checkout.settle_locked(eur, lock_id, store)` settles at the locked rate while
the lock is valid (strictly before `expires_at`) and refuses an expired, unknown
or already-used lock before anything is posted. Locks are single-use and held
in memory. Quotes come from an injectable `quote_source`; a real FX provider
client reads its credentials from the runtime environment, never from the repo.

Run the included tests from this directory with `python3 -m unittest -v`.
The project has no third-party dependencies and makes no external calls.
