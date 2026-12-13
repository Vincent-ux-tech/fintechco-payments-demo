"""24-hour EUR to USD rate locks.

A customer locks the current quote; settlement then uses the locked rate until
the lock expires, after which it is refused. Locks are single-use. The rate is
kept as the exact base-ten string the quote source returned, never a float.

Quotes come from an injectable ``quote_source`` (default: the synthetic
``quotes.get_quote`` table). A real FX provider client plugs in there; it must
read its credentials from the runtime environment, never from this repository.
"""
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Callable, Dict, Set

from .quotes import UnknownPair, get_quote

LOCK_TTL = timedelta(hours=24)
LOCKABLE_PAIRS = frozenset({"EURUSD"})


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class RateLock:
    lock_id: str
    pair: str
    rate: str
    locked_at: datetime
    expires_at: datetime

    def is_valid_at(self, now: datetime) -> bool:
        # Valid strictly before expiry: at exactly expires_at the lock is expired.
        return now < self.expires_at


class LockNotFound(KeyError):
    """No lock exists with this id."""


class LockExpired(Exception):
    """The lock's 24-hour window has ended; settlement is refused."""


class LockAlreadyUsed(Exception):
    """The lock has already been used for a settlement."""


def _require_utc(now: datetime) -> datetime:
    if now.tzinfo is None or now.utcoffset() is None:
        raise ValueError("clock must return a timezone-aware datetime")
    return now.astimezone(timezone.utc)


class RateLockStore:
    """In-memory lock store. Not durable: a restart loses all locks."""

    def __init__(
        self,
        clock: Callable[[], datetime] = utc_now,
        quote_source: Callable[[str], str] = get_quote,
    ) -> None:
        self._clock = clock
        self._quote_source = quote_source
        self._locks: Dict[str, RateLock] = {}
        self._used: Set[str] = set()
        self._mutex = threading.Lock()

    def _now(self) -> datetime:
        return _require_utc(self._clock())

    def lock(self, pair: str = "EURUSD") -> RateLock:
        key = pair.replace("/", "").upper()
        if key not in LOCKABLE_PAIRS:
            raise UnknownPair(f"Rate locks are not offered for {pair!r}")
        rate = self._quote_source(key)
        if not isinstance(rate, str):
            raise TypeError("quote source must return the rate as a string")
        now = self._now()
        new_lock = RateLock(
            lock_id=uuid.uuid4().hex,
            pair=key,
            rate=rate,
            locked_at=now,
            expires_at=now + LOCK_TTL,
        )
        with self._mutex:
            self._locks[new_lock.lock_id] = new_lock
        return new_lock

    def _check(self, lock_id: str, now: datetime) -> RateLock:
        try:
            found = self._locks[lock_id]
        except KeyError:
            raise LockNotFound(lock_id) from None
        if lock_id in self._used:
            raise LockAlreadyUsed(lock_id)
        if not found.is_valid_at(now):
            raise LockExpired(
                f"Lock {lock_id} expired at {found.expires_at.isoformat()}"
            )
        return found

    def resolve(self, lock_id: str) -> RateLock:
        """Return a usable lock without consuming it, or raise."""
        now = self._now()
        with self._mutex:
            return self._check(lock_id, now)

    def claim(self, lock_id: str) -> RateLock:
        """Atomically check a lock and mark it used, or raise."""
        now = self._now()
        with self._mutex:
            found = self._check(lock_id, now)
            self._used.add(lock_id)
            return found
