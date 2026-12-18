"""Checkout response for a validated quote."""
from datetime import datetime
from typing import Optional

from .ledger import post_usd
from .locks import LockStore, consume_lock, rate_for_settlement
from .receipt import receipt_total


def settle(
    eur: str,
    rate: Optional[str] = None,
    *,
    lock_id: Optional[str] = None,
    now: Optional[datetime] = None,
    store: Optional[LockStore] = None,
) -> dict:
    """Settle a EUR payment at ``rate`` or at the rate held by ``lock_id``.

    Exactly one of ``rate`` and ``lock_id`` must be given. With a lock, an
    expired, unknown or already-used lock is refused and nothing is posted.
    The lock is consumed only once the amounts have been computed.
    """
    if (rate is None) == (lock_id is None):
        raise ValueError("Give exactly one of rate or lock_id")

    if lock_id is not None:
        rate = rate_for_settlement(lock_id, now=now, store=store)

    result = {
        "posted_usd": post_usd(eur, rate),
        "receipt_usd": receipt_total(eur, rate),
    }

    if lock_id is not None:
        consume_lock(lock_id, store=store)
    return result
