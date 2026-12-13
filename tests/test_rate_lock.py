import unittest
from datetime import datetime, timedelta

from payments.quotes import UnknownPair, get_quote
from payments.rate_lock import LOCK_TTL, RateLockStore
from tests.fakes import FakeClock


class RateLockTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.store = RateLockStore(clock=self.clock)

    def test_lock_holds_current_quote_for_24_hours(self):
        rate_lock = self.store.lock("EURUSD")
        self.assertEqual(rate_lock.rate, get_quote("EURUSD"))
        self.assertEqual(rate_lock.pair, "EURUSD")
        self.assertEqual(rate_lock.locked_at, self.clock.now)
        self.assertEqual(rate_lock.expires_at - rate_lock.locked_at, timedelta(hours=24))
        self.assertEqual(LOCK_TTL, timedelta(hours=24))

    def test_pair_spelling_is_normalised(self):
        self.assertEqual(self.store.lock("eur/usd").pair, "EURUSD")

    def test_unknown_pair_is_refused(self):
        with self.assertRaises(UnknownPair):
            self.store.lock("EURJPY")

    def test_unknown_quote_from_source_is_rejected_and_nothing_is_locked(self):
        # The quote source (later, the FX provider) has no quote for the pair.
        def no_quote(pair):
            raise UnknownPair(f"No quote for {pair!r}")

        store = RateLockStore(clock=self.clock, quote_source=no_quote)
        with self.assertRaises(UnknownPair):
            store.lock("EURUSD")
        self.assertEqual(store._locks, {})

    def test_quoted_but_unsupported_pair_is_refused(self):
        # GBPUSD has a quote, but settlement converts EUR amounts only.
        with self.assertRaises(UnknownPair):
            self.store.lock("GBPUSD")

    def test_lock_ids_are_unique(self):
        ids = {self.store.lock().lock_id for _ in range(500)}
        self.assertEqual(len(ids), 500)

    def test_naive_clock_is_rejected(self):
        store = RateLockStore(clock=lambda: datetime(2026, 12, 13, 9, 0))
        with self.assertRaises(ValueError):
            store.lock()

    def test_rate_comes_from_injected_quote_source(self):
        store = RateLockStore(clock=self.clock, quote_source=lambda pair: "1.2345")
        self.assertEqual(store.lock().rate, "1.2345")

    def test_float_rate_from_quote_source_is_rejected(self):
        store = RateLockStore(clock=self.clock, quote_source=lambda pair: 1.2345)
        with self.assertRaises(ValueError):
            store.lock()

    def test_non_positive_or_non_finite_rate_is_rejected(self):
        for bad in ["0", "-1.07", "NaN", "Infinity", "abc"]:
            with self.subTest(rate=bad):
                store = RateLockStore(clock=self.clock, quote_source=lambda pair: bad)
                with self.assertRaises(ValueError):
                    store.lock()
