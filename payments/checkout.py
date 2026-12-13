"""Checkout response for a validated quote."""
from decimal import Decimal, InvalidOperation

from .ledger import post_usd
from .rate_lock import RateLockStore
from .receipt import receipt_total


def settle(eur: str, rate: str) -> dict:
    return {
        "posted_usd": post_usd(eur, rate),
        "receipt_usd": receipt_total(eur, rate),
    }


def settle_locked(eur: str, lock_id: str, store: RateLockStore) -> dict:
    """Settle one payment at the rate held by a rate lock.

    Raises a RateLockError subclass (UnknownLock, LockAlreadyUsed, LockExpired)
    when settlement is refused. The EUR amount is checked before the lock is
    used, so a bad amount does not use up the customer's lock.
    """
    try:
        amount = Decimal(eur)
    except InvalidOperation:
        raise ValueError("EUR amount is not a number") from None
    if not amount.is_finite() or amount <= 0:
        raise ValueError("EUR amount must be positive and finite")

    rate_lock = store.consume(lock_id)
    payment = settle(eur, rate_lock.rate)
    payment["rate"] = rate_lock.rate
    payment["lock_id"] = rate_lock.lock_id
    return payment
