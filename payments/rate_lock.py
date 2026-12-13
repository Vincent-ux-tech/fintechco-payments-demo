"""24-hour EUR to USD rate locks.

A customer locks the current EURUSD quote. One payment, of any EUR amount, can
then settle at the locked rate until the lock expires. The first successful
settlement uses the lock up. An expired lock is refused: there is never a
fallback to the current rate.

Locks are kept in memory: this synthetic service has no database. A production
store must keep the same rules and make `consume` atomic.
"""
import secrets
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Callable, Dict, Set

from .quotes import UnknownPair, get_quote

LOCK_TTL = timedelta(hours=24)
SUPPORTED_PAIRS = frozenset({"EURUSD"})


class RateLockError(Exception):
    """A settlement against a rate lock is refused."""


class UnknownLock(RateLockError):
    """No lock exists with this id."""


class LockExpired(RateLockError):
    """The lock reached its expiry time before settlement."""


class LockAlreadyUsed(RateLockError):
    """The lock has already settled a payment."""


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


@dataclass(frozen=True)
class RateLock:
    lock_id: str
    pair: str
    rate: str
    locked_at: datetime
    expires_at: datetime


def _aware(moment: datetime) -> datetime:
    if moment.tzinfo is None or moment.utcoffset() is None:
        raise ValueError("Rate-lock clock must return a timezone-aware datetime")
    return moment


def _checked_rate(rate: object) -> str:
    """Accept a rate only as a finite, positive base-ten string."""
    if not isinstance(rate, str):
        raise ValueError("Quote source must return the rate as a string")
    try:
        value = Decimal(rate)
    except InvalidOperation:
        raise ValueError("Quote source returned a rate that is not a number") from None
    if not value.is_finite() or value <= 0:
        raise ValueError("Quote source returned a rate that is not positive and finite")
    return rate


class RateLockStore:
    """In-memory rate locks.

    `clock` returns the current time (timezone-aware). `quote_source` maps a
    pair such as "EURUSD" to its current rate string; it defaults to the
    synthetic quote table and is where an FX provider client would plug in.
    """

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

    def lock(self, pair: str = "EURUSD") -> RateLock:
        """Lock the current rate for `pair` for LOCK_TTL."""
        key = pair.replace("/", "").upper()
        if key not in SUPPORTED_PAIRS:
            raise UnknownPair(f"Rate locks are not offered for {pair!r}")
        rate = _checked_rate(self._quote_source(key))
        locked_at = _aware(self._clock())
        rate_lock = RateLock(
            lock_id=secrets.token_urlsafe(16),
            pair=key,
            rate=rate,
            locked_at=locked_at,
            expires_at=locked_at + LOCK_TTL,
        )
        with self._mutex:
            self._locks[rate_lock.lock_id] = rate_lock
        return rate_lock

    def consume(self, lock_id: str) -> RateLock:
        """Use the lock for one settlement, or raise a RateLockError.

        The check and the marking happen under one mutex, so two concurrent
        settlements cannot both use the same lock. Error messages leave out
        the lock id, which acts as a bearer token.
        """
        with self._mutex:
            rate_lock = self._locks.get(lock_id)
            if rate_lock is None:
                raise UnknownLock("No such rate lock")
            if lock_id in self._used:
                raise LockAlreadyUsed("Rate lock has already been used")
            if _aware(self._clock()) >= rate_lock.expires_at:
                raise LockExpired("Rate lock has expired")
            self._used.add(lock_id)
            return rate_lock
