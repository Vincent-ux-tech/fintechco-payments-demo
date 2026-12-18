"""24-hour rate locks for EUR to USD settlement.

A customer locks the current EURUSD quote. Settlement then uses the locked rate,
whatever the market does, until the lock expires; after that it is refused.

Rules:
- A lock is valid on the half-open interval [locked_at, expires_at): at
  exactly expires_at, or later, settlement is refused.
- A lock settles at most one payment.
- Times are timezone-aware UTC from an injected clock. The server clock is
  authoritative.

The store is in memory: this service makes no network calls. A real deployment
needs a durable store with an atomic check-and-consume.
"""
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Set

from .quotes import get_quote

LOCK_TTL = timedelta(hours=24)
LOCKABLE_PAIRS = frozenset({"EURUSD"})


@dataclass(frozen=True)
class RateLock:
    lock_id: str
    pair: str
    rate: str  # base-ten string, as quoted; never a float
    locked_at: datetime
    expires_at: datetime


class LockError(Exception):
    """Base class for refused rate-lock operations."""


class LockNotFound(LockError):
    """No lock exists with this id."""


class LockExpired(LockError):
    """The lock reached its expiry time; settlement is refused."""


class LockAlreadyUsed(LockError):
    """The lock has already settled a payment."""


def _utc_now() -> datetime:
    return datetime.now(timezone.utc)


class LockStore:
    def __init__(self, now: Callable[[], datetime] = _utc_now):
        self._now = now
        self._locks: Dict[str, RateLock] = {}
        self._used: Set[str] = set()

    def _current_time(self) -> datetime:
        current = self._now()
        if current.tzinfo is None or current.utcoffset() is None:
            raise ValueError("clock must return a timezone-aware datetime")
        return current.astimezone(timezone.utc)

    def lock(self, pair: str = "EURUSD") -> RateLock:
        """Lock the current quote for pair; only EURUSD can be locked."""
        rate = get_quote(pair)  # raises UnknownPair for pairs with no quote
        key = pair.replace("/", "").upper()
        if key not in LOCKABLE_PAIRS:
            raise ValueError(f"Rate locks are not offered for {pair!r}")
        locked_at = self._current_time()
        rate_lock = RateLock(
            lock_id=uuid.uuid4().hex,
            pair=key,
            rate=rate,
            locked_at=locked_at,
            expires_at=locked_at + LOCK_TTL,
        )
        self._locks[rate_lock.lock_id] = rate_lock
        return rate_lock

    def get(self, lock_id: str) -> RateLock:
        try:
            return self._locks[lock_id]
        except KeyError:
            raise LockNotFound(f"No rate lock {lock_id!r}") from None

    def consume(self, lock_id: str) -> RateLock:
        """Return the lock for settlement and mark it used.

        Raises LockNotFound, LockAlreadyUsed or LockExpired; a refused lock is
        left as it was.
        """
        rate_lock = self.get(lock_id)
        if lock_id in self._used:
            raise LockAlreadyUsed(f"Rate lock {lock_id!r} has already been used")
        if self._current_time() >= rate_lock.expires_at:
            raise LockExpired(
                f"Rate lock {lock_id!r} expired at {rate_lock.expires_at.isoformat()}"
            )
        self._used.add(lock_id)
        return rate_lock
