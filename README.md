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

## Rate locks

A customer can lock the current EURUSD quote for 24 hours
(`payments/rate_lock.py`, `RateLockStore.lock`). One payment, of any EUR amount,
then settles at the locked rate (`payments/checkout.py`, `settle_locked`). The
first successful settlement uses the lock up. At or after its expiry time a lock
is refused (`LockExpired`); there is no fallback to the current rate. Amounts
are still posted by the ledger, so the accounting contract above applies
unchanged. Locks are held in memory only.

Run the included tests from this directory with `python3 -m unittest -v`.
The project has no third-party dependencies and makes no external calls.
