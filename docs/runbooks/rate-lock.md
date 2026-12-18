# Runbook: EURUSD rate lock

## What it does

`LockStore.lock()` captures the current EURUSD quote for 24 hours.
`checkout.settle_locked(eur, lock_id, store)` settles **one** payment at that rate.
The receipt amount is the ledger posting itself, as for any settlement.

| Situation | Result |
|---|---|
| Before `expires_at` (locked_at + 24 h), first use | Settled at the locked rate |
| At exactly `expires_at` or later | `LockExpired`: refused, nothing posted |
| Lock already settled a payment | `LockAlreadyUsed`: refused, nothing posted |
| Unknown lock id | `LockNotFound`: refused, nothing posted |

All times are UTC on the server clock. The customer's device clock does not count.

## Customer reports a refused settlement

1. Find the lock id and compare the refusal time with `expires_at`.
2. `LockExpired`: this is expected behavior. The customer must request a new quote at the current rate.
   Do not settle at the old rate by hand.
3. `LockAlreadyUsed`: check the ledger for the earlier posting under that lock before taking any other action.
4. `LockNotFound`: locks are kept in memory, so a restart clears them. The customer
   must re-quote. Report repeated cases: a durable store is needed before real traffic.

## Known limits (experiment)

- The store is in memory and single-process, with no atomic consume across nodes.
- No maximum EUR amount is bound to a lock yet. FX exposure needs treasury sign-off.
