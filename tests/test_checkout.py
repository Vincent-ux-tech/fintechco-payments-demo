import threading
import unittest
from datetime import timedelta
from unittest import mock

from payments import quotes
from payments.checkout import settle, settle_locked
from payments.rate_lock import (
    LockAlreadyUsed,
    LockExpired,
    RateLockError,
    RateLockStore,
    UnknownLock,
)
from tests.fakes import FakeClock


class SettlementTests(unittest.TestCase):
    def test_exact_cents(self):
        self.assertEqual(settle("25.00", "1.08")["posted_usd"], "27.00")

    def test_fractional_cent(self):
        self.assertEqual(settle("10.00", "1.0718")["posted_usd"], "10.72")

    def test_whole_dollars(self):
        self.assertEqual(settle("100.00", "1")["posted_usd"], "100.00")


class LockedSettlementTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.store = RateLockStore(clock=self.clock)

    def test_settles_at_locked_rate_after_quote_moves(self):
        rate_lock = self.store.lock()
        self.clock.advance(timedelta(hours=23))
        with mock.patch.dict(quotes.REFERENCE_RATES, {"EURUSD": "1.2000"}):
            payment = settle_locked("10.00", rate_lock.lock_id, self.store)
        self.assertEqual(payment["rate"], "1.0718")
        self.assertEqual(payment["posted_usd"], "10.72")
        self.assertEqual(payment["receipt_usd"], "10.72")
        self.assertEqual(payment["lock_id"], rate_lock.lock_id)

    def test_accepted_just_before_expiry(self):
        rate_lock = self.store.lock()
        self.clock.now = rate_lock.expires_at - timedelta(microseconds=1)
        payment = settle_locked("10.00", rate_lock.lock_id, self.store)
        self.assertEqual(payment["posted_usd"], "10.72")

    def test_refused_at_expiry(self):
        rate_lock = self.store.lock()
        self.clock.now = rate_lock.expires_at
        with self.assertRaises(LockExpired):
            settle_locked("10.00", rate_lock.lock_id, self.store)

    def test_refused_after_expiry(self):
        rate_lock = self.store.lock()
        self.clock.now = rate_lock.expires_at + timedelta(seconds=1)
        with self.assertRaises(LockExpired):
            settle_locked("10.00", rate_lock.lock_id, self.store)

    def test_valid_one_second_before_24_hours(self):
        rate_lock = self.store.lock()
        self.clock.advance(timedelta(hours=24) - timedelta(seconds=1))
        payment = settle_locked("10.00", rate_lock.lock_id, self.store)
        self.assertEqual(payment["rate"], "1.0718")
        self.assertEqual(payment["posted_usd"], "10.72")

    def test_expired_at_exactly_24_hours(self):
        # Measured from the lock time, independently of expires_at.
        rate_lock = self.store.lock()
        self.clock.advance(timedelta(hours=24))
        with self.assertRaises(LockExpired):
            settle_locked("10.00", rate_lock.lock_id, self.store)

    def test_lock_settles_only_one_payment(self):
        rate_lock = self.store.lock()
        settle_locked("10.00", rate_lock.lock_id, self.store)
        with self.assertRaises(LockAlreadyUsed):
            settle_locked("20.00", rate_lock.lock_id, self.store)

    def test_unknown_lock_is_refused(self):
        with self.assertRaises(UnknownLock):
            settle_locked("10.00", "no-such-lock", self.store)

    def test_refusals_share_a_base_class(self):
        for error in (UnknownLock, LockExpired, LockAlreadyUsed):
            self.assertTrue(issubclass(error, RateLockError))

    def test_bad_amount_does_not_use_up_the_lock(self):
        rate_lock = self.store.lock()
        for bad in ["abc", "NaN", "0", "-5.00"]:
            with self.subTest(eur=bad):
                with self.assertRaises(ValueError):
                    settle_locked(bad, rate_lock.lock_id, self.store)
        payment = settle_locked("10.00", rate_lock.lock_id, self.store)
        self.assertEqual(payment["posted_usd"], "10.72")

    def test_half_cent_on_locked_rate_rounds_up_on_both_amounts(self):
        store = RateLockStore(clock=self.clock, quote_source=lambda pair: "1.135")
        rate_lock = store.lock()
        payment = settle_locked("3.00", rate_lock.lock_id, store)
        self.assertEqual(payment["posted_usd"], "3.41")
        self.assertEqual(payment["receipt_usd"], "3.41")

    def test_concurrent_settlements_use_the_lock_once(self):
        rate_lock = self.store.lock()
        workers = 8
        barrier = threading.Barrier(workers)
        results = []
        results_mutex = threading.Lock()

        def attempt():
            barrier.wait()
            try:
                settle_locked("10.00", rate_lock.lock_id, self.store)
                outcome = "settled"
            except LockAlreadyUsed:
                outcome = "refused"
            with results_mutex:
                results.append(outcome)

        threads = [threading.Thread(target=attempt) for _ in range(workers)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        self.assertEqual(results.count("settled"), 1)
        self.assertEqual(results.count("refused"), workers - 1)
