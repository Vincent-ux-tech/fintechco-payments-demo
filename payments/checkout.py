"""Checkout response for a validated quote."""
from .ledger import post_usd
from .rate_lock import LockStore
from .receipt import receipt_total


def settle(eur: str, rate: str) -> dict:
    return {
        "posted_usd": post_usd(eur, rate),
        "receipt_usd": receipt_total(eur, rate),
    }


def settle_locked(eur: str, lock_id: str, store: LockStore) -> dict:
    """Settle at a locked rate.

    Raises LockNotFound, LockExpired or LockAlreadyUsed before anything is
    posted, so a refused settlement leaves no partial result.
    """
    rate_lock = store.consume(lock_id)
    result = settle(eur, rate_lock.rate)
    return {**result, "rate": rate_lock.rate, "lock_id": rate_lock.lock_id}
