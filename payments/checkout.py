"""Checkout response for a validated quote."""
from .ledger import post_usd
from .rate_lock import RateLockStore
from .receipt import receipt_total


def settle(eur: str, rate: str) -> dict:
    return {
        "posted_usd": post_usd(eur, rate),
        "receipt_usd": receipt_total(eur, rate),
    }


def settle_locked(eur: str, lock_id: str, store: RateLockStore) -> dict:
    """Settle at a previously locked rate.

    The lock is checked (and consumed) before anything is posted, so an
    expired, unknown or already-used lock never produces a ledger posting.
    """
    lock = store.claim(lock_id)
    result = settle(eur, lock.rate)
    return {**result, "rate": lock.rate, "lock_id": lock.lock_id}
