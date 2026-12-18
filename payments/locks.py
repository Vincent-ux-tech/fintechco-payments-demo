"""24-hour EUR->USD rate locks (pilot).

A customer locks the current indicative EURUSD quote. Settlement then uses the
locked rate until the lock expires; after that, settlement is refused.

Pilot rules:
- EURUSD only.
- A lock is single-use: the first successful settlement consumes it.
- Expiry is exclusive: at ``now >= expires_at`` the lock is expired.
- All timestamps are timezone-aware; naive datetimes are rejected.
- Locks live in memory only and are lost on restart (see the runbook).

Rates stay base-ten strings. This module never converts money itself: the
amount is still computed by ``ledger.post_usd``.
"""
import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional, Set

from .quotes import get_quote

LOCK_DURATION = timedelta(hours=24)
SUPPORTED_PAIR = "EURUSD"


class LockError(ValueError):
    """Base class for rate-lock refusals."""


class UnsupportedLockPair(LockError):
    """Only EURUSD can be locked in the pilot."""


class LockNotFound(LockError):
    """No lock exists with this id."""


class LockExpired(LockError):
    """The lock is past its expiry; settlement is refused."""


class LockAlreadyUsed(LockError):
    """The lock was already consumed by a settlement."""


@dataclass(frozen=True)
class RateLock:
    lock_id: str
    pair: str
    rate: str
    created_at: datetime
    expires_at: datetime


def _aware_now(now: Optional[datetime]) -> datetime:
    if now is None:
        return datetime.now(timezone.utc)
    if now.tzinfo is None or now.tzinfo.utcoffset(now) is None:
        raise ValueError("now must be timezone-aware")
    return now


class LockStore:
    """In-memory lock storage. Not durable: locks do not survive a restart."""

    def __init__(self) -> None:
        self._locks: Dict[str, RateLock] = {}
        self._used: Set[str] = set()
        self._mutex = threading.Lock()

    def add(self, lock: RateLock) -> None:
        with self._mutex:
            self._locks[lock.lock_id] = lock

    def get(self, lock_id: str) -> RateLock:
        with self._mutex:
            try:
                return self._locks[lock_id]
            except KeyError:
                raise LockNotFound(f"No rate lock {lock_id!r}") from None

    def is_used(self, lock_id: str) -> bool:
        with self._mutex:
            return lock_id in self._used

    def consume(self, lock_id: str) -> None:
        """Mark a lock used; refuses a second use atomically."""
        with self._mutex:
            if lock_id not in self._locks:
                raise LockNotFound(f"No rate lock {lock_id!r}")
            if lock_id in self._used:
                raise LockAlreadyUsed(f"Rate lock {lock_id!r} was already used")
            self._used.add(lock_id)

    def clear(self) -> None:
        with self._mutex:
            self._locks.clear()
            self._used.clear()


DEFAULT_STORE = LockStore()


def lock_rate(
    pair: str,
    now: Optional[datetime] = None,
    store: Optional[LockStore] = None,
) -> RateLock:
    """Lock the current indicative quote for ``pair`` for 24 hours."""
    if pair.replace("/", "").upper() != SUPPORTED_PAIR:
        raise UnsupportedLockPair(f"Only {SUPPORTED_PAIR} can be locked, got {pair!r}")
    created_at = _aware_now(now)
    lock = RateLock(
        lock_id=secrets.token_urlsafe(16),
        pair=SUPPORTED_PAIR,
        rate=get_quote(SUPPORTED_PAIR),
        created_at=created_at,
        expires_at=created_at + LOCK_DURATION,
    )
    (store or DEFAULT_STORE).add(lock)
    return lock


def get_lock(lock_id: str, store: Optional[LockStore] = None) -> RateLock:
    return (store or DEFAULT_STORE).get(lock_id)


def rate_for_settlement(
    lock_id: str,
    now: Optional[datetime] = None,
    store: Optional[LockStore] = None,
) -> str:
    """Return the locked rate, or refuse. Does not consume the lock."""
    store = store or DEFAULT_STORE
    lock = store.get(lock_id)
    if _aware_now(now) >= lock.expires_at:
        raise LockExpired(f"Rate lock {lock_id!r} expired at {lock.expires_at.isoformat()}")
    if store.is_used(lock_id):
        raise LockAlreadyUsed(f"Rate lock {lock_id!r} was already used")
    return lock.rate


def consume_lock(lock_id: str, store: Optional[LockStore] = None) -> None:
    (store or DEFAULT_STORE).consume(lock_id)
