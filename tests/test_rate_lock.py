import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from payments import checkout
from payments.checkout import settle_locked
from payments.quotes import UnknownPair
from payments.rate_lock import (
    LOCK_TTL,
    LockAlreadyUsed,
    LockExpired,
    LockNotFound,
    RateLockStore,
)

T0 = datetime(2026, 12, 13, 9, 0, tzinfo=timezone.utc)


class FakeClock:
    def __init__(self, now):
        self.now = now

    def __call__(self):
        return self.now


class FakeQuotes:
    def __init__(self, rate):
        self.rate = rate

    def __call__(self, pair):
        return self.rate


class RateLockTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock(T0)
        self.quotes = FakeQuotes("1.0718")
        self.store = RateLockStore(clock=self.clock, quote_source=self.quotes)

    def test_lock_keeps_quote_as_string_for_24_hours(self):
        lock = self.store.lock("EURUSD")
        self.assertEqual(lock.rate, "1.0718")
        self.assertIsInstance(lock.rate, str)
        self.assertEqual(lock.locked_at, T0)
        self.assertEqual(lock.expires_at, T0 + timedelta(hours=24))
        self.assertEqual(LOCK_TTL, timedelta(hours=24))

    def test_default_source_is_the_reference_table(self):
        lock = RateLockStore(clock=self.clock).lock("eur/usd")
        self.assertEqual((lock.pair, lock.rate), ("EURUSD", "1.0718"))

    def test_settlement_uses_locked_rate_after_market_moves(self):
        lock = self.store.lock()
        self.quotes.rate = "1.2000"
        self.clock.now = T0 + timedelta(hours=23)
        payment = settle_locked("10.00", lock.lock_id, self.store)
        self.assertEqual(payment["rate"], "1.0718")
        self.assertEqual(payment["posted_usd"], "10.72")

    def test_accepted_one_second_before_expiry(self):
        lock = self.store.lock()
        self.clock.now = lock.expires_at - timedelta(seconds=1)
        self.assertEqual(
            settle_locked("10.00", lock.lock_id, self.store)["posted_usd"], "10.72"
        )

    def test_refused_at_and_after_expiry(self):
        for offset in (timedelta(0), timedelta(seconds=1), timedelta(days=3)):
            with self.subTest(offset=offset):
                lock = self.store.lock()
                self.clock.now = lock.expires_at + offset
                with self.assertRaises(LockExpired):
                    settle_locked("10.00", lock.lock_id, self.store)
                self.clock.now = T0

    def test_refusal_posts_nothing(self):
        lock = self.store.lock()
        self.clock.now = lock.expires_at
        with mock.patch.object(checkout, "settle") as settle:
            with self.assertRaises(LockExpired):
                settle_locked("10.00", lock.lock_id, self.store)
            with self.assertRaises(LockNotFound):
                settle_locked("10.00", "no-such-lock", self.store)
        settle.assert_not_called()

    def test_unknown_lock_is_refused(self):
        with self.assertRaises(LockNotFound):
            settle_locked("10.00", "no-such-lock", self.store)

    def test_lock_is_single_use(self):
        lock = self.store.lock()
        settle_locked("10.00", lock.lock_id, self.store)
        with self.assertRaises(LockAlreadyUsed):
            settle_locked("10.00", lock.lock_id, self.store)

    def test_resolve_does_not_consume(self):
        lock = self.store.lock()
        self.assertEqual(self.store.resolve(lock.lock_id), lock)
        settle_locked("10.00", lock.lock_id, self.store)

    def test_locked_settlement_keeps_receipt_equal_to_posting(self):
        lock = self.store.lock()
        payment = settle_locked("125.00", lock.lock_id, self.store)
        self.assertEqual(payment["posted_usd"], "133.98")
        self.assertEqual(payment["receipt_usd"], payment["posted_usd"])

    def test_only_eurusd_can_be_locked(self):
        with self.assertRaises(UnknownPair):
            self.store.lock("GBPUSD")

    def test_valid_one_second_before_24_hours(self):
        lock = self.store.lock()
        self.clock.now = T0 + timedelta(hours=24) - timedelta(seconds=1)
        payment = settle_locked("2.50", lock.lock_id, self.store)
        self.assertEqual(payment["rate"], "1.0718")
        self.assertEqual(payment["posted_usd"], "2.68")

    def test_expired_at_exactly_24_hours(self):
        lock = self.store.lock()
        self.clock.now = T0 + timedelta(hours=24)
        with self.assertRaises(LockExpired):
            settle_locked("2.50", lock.lock_id, self.store)

    def test_unknown_quote_is_rejected(self):
        # A pair with no quote at all cannot be locked.
        with self.assertRaises(UnknownPair):
            RateLockStore(clock=self.clock).lock("EURJPY")

    def test_quote_source_without_a_quote_is_rejected(self):
        def no_quote(pair):
            raise UnknownPair(f"No quote for {pair!r}")

        store = RateLockStore(clock=self.clock, quote_source=no_quote)
        with self.assertRaises(UnknownPair):
            store.lock("EURUSD")

    def test_naive_clock_is_rejected(self):
        store = RateLockStore(clock=lambda: datetime(2026, 12, 13, 9, 0))
        with self.assertRaises(ValueError):
            store.lock()

    def test_non_string_rate_is_rejected(self):
        store = RateLockStore(clock=self.clock, quote_source=lambda pair: 1.0718)
        with self.assertRaises(TypeError):
            store.lock()


if __name__ == "__main__":
    unittest.main()
