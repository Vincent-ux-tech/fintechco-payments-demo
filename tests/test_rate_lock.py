import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from payments import quotes
from payments.checkout import settle_locked
from payments.quotes import UnknownPair
from payments.rate_lock import (
    LOCK_TTL,
    LockAlreadyUsed,
    LockExpired,
    LockNotFound,
    LockStore,
)

START = datetime(2026, 12, 18, 9, 0, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self, start=START):
        self.current = start

    def __call__(self):
        return self.current

    def advance(self, delta):
        self.current += delta


class RateLockTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.store = LockStore(now=self.clock)

    def test_lock_captures_current_quote_for_24_hours(self):
        rate_lock = self.store.lock("EURUSD")
        self.assertEqual(rate_lock.rate, "1.0718")
        self.assertIsInstance(rate_lock.rate, str)
        self.assertEqual(rate_lock.locked_at, START)
        self.assertEqual(rate_lock.expires_at - rate_lock.locked_at, timedelta(hours=24))
        self.assertEqual(LOCK_TTL, timedelta(hours=24))

    def test_locked_rate_holds_when_market_moves(self):
        rate_lock = self.store.lock()
        with mock.patch.dict(quotes.REFERENCE_RATES, {"EURUSD": "1.2000"}):
            payment = settle_locked("100.00", rate_lock.lock_id, self.store)
        self.assertEqual(payment["rate"], "1.0718")
        self.assertEqual(payment["posted_usd"], "107.18")
        self.assertEqual(payment["receipt_usd"], payment["posted_usd"])

    def test_valid_one_second_before_24_hours(self):
        rate_lock = self.store.lock()
        self.clock.advance(timedelta(hours=24) - timedelta(seconds=1))
        payment = settle_locked("10.00", rate_lock.lock_id, self.store)
        self.assertEqual(payment["posted_usd"], "10.72")
        self.assertEqual(payment["lock_id"], rate_lock.lock_id)

    def test_expired_at_exactly_24_hours(self):
        rate_lock = self.store.lock()
        self.clock.advance(timedelta(hours=24))
        with self.assertRaises(LockExpired):
            settle_locked("10.00", rate_lock.lock_id, self.store)

    def test_expired_lock_stays_refused(self):
        rate_lock = self.store.lock()
        self.clock.advance(timedelta(hours=25))
        with self.assertRaises(LockExpired):
            settle_locked("10.00", rate_lock.lock_id, self.store)
        with self.assertRaises(LockExpired):
            settle_locked("10.00", rate_lock.lock_id, self.store)

    def test_unknown_lock_is_rejected(self):
        self.store.lock()
        with self.assertRaises(LockNotFound):
            settle_locked("10.00", "no-such-lock", self.store)

    def test_lock_settles_only_one_payment(self):
        rate_lock = self.store.lock()
        settle_locked("10.00", rate_lock.lock_id, self.store)
        with self.assertRaises(LockAlreadyUsed):
            settle_locked("10.00", rate_lock.lock_id, self.store)

    def test_unknown_pair_cannot_be_locked(self):
        with self.assertRaises(UnknownPair):
            self.store.lock("EURJPY")

    def test_only_eurusd_can_be_locked(self):
        with self.assertRaises(ValueError):
            self.store.lock("GBPUSD")

    def test_naive_clock_is_rejected(self):
        store = LockStore(now=lambda: datetime(2026, 12, 18, 9, 0))
        with self.assertRaises(ValueError):
            store.lock()

    def test_locked_half_cent_receipt_matches_posting(self):
        rate_lock = self.store.lock()
        payment = settle_locked("125.00", rate_lock.lock_id, self.store)
        self.assertEqual(payment["posted_usd"], "133.98")
        self.assertEqual(payment["receipt_usd"], "133.98")


if __name__ == "__main__":
    unittest.main()
