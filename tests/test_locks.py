import unittest
from datetime import datetime, timedelta, timezone
from unittest import mock

from payments import quotes
from payments.checkout import settle
from payments.locks import (
    LockAlreadyUsed,
    LockExpired,
    LockNotFound,
    LockStore,
    UnsupportedLockPair,
    get_lock,
    lock_rate,
    rate_for_settlement,
)

T0 = datetime(2026, 12, 18, 9, 0, 0, tzinfo=timezone.utc)
DAY = timedelta(hours=24)


class LockRateTests(unittest.TestCase):
    def setUp(self):
        self.store = LockStore()

    def test_locks_current_quote_for_24_hours(self):
        lock = lock_rate("EURUSD", now=T0, store=self.store)
        self.assertEqual(lock.rate, quotes.get_quote("EURUSD"))
        self.assertEqual(lock.created_at, T0)
        self.assertEqual(lock.expires_at, T0 + DAY)
        self.assertEqual(get_lock(lock.lock_id, store=self.store), lock)

    def test_pair_spelling_is_normalised(self):
        lock = lock_rate("eur/usd", now=T0, store=self.store)
        self.assertEqual(lock.pair, "EURUSD")

    def test_other_pairs_are_unsupported(self):
        for pair in ("GBPUSD", "EURGBP", "EURJPY"):
            with self.subTest(pair=pair):
                with self.assertRaises(UnsupportedLockPair):
                    lock_rate(pair, now=T0, store=self.store)

    def test_lock_ids_are_unique_and_unguessable_length(self):
        ids = {lock_rate("EURUSD", now=T0, store=self.store).lock_id for _ in range(50)}
        self.assertEqual(len(ids), 50)
        self.assertTrue(all(len(i) >= 16 for i in ids))

    def test_naive_datetime_is_rejected(self):
        with self.assertRaises(ValueError):
            lock_rate("EURUSD", now=datetime(2026, 12, 18, 9, 0, 0), store=self.store)


class RateForSettlementTests(unittest.TestCase):
    def setUp(self):
        self.store = LockStore()
        self.lock = lock_rate("EURUSD", now=T0, store=self.store)

    def test_valid_just_before_expiry(self):
        just_before = T0 + DAY - timedelta(seconds=1)
        rate = rate_for_settlement(self.lock.lock_id, now=just_before, store=self.store)
        self.assertEqual(rate, self.lock.rate)

    def test_refused_exactly_at_expiry(self):
        with self.assertRaises(LockExpired):
            rate_for_settlement(self.lock.lock_id, now=T0 + DAY, store=self.store)

    def test_refused_after_expiry(self):
        with self.assertRaises(LockExpired):
            rate_for_settlement(
                self.lock.lock_id, now=T0 + DAY + timedelta(hours=1), store=self.store
            )

    def test_unknown_lock(self):
        with self.assertRaises(LockNotFound):
            rate_for_settlement("nope", now=T0, store=self.store)

    def test_naive_datetime_is_rejected(self):
        with self.assertRaises(ValueError):
            rate_for_settlement(
                self.lock.lock_id, now=datetime(2026, 12, 18, 10, 0, 0), store=self.store
            )

    def test_non_utc_aware_datetime_is_compared_correctly(self):
        paris = timezone(timedelta(hours=1))
        # 10:00:00+01:00 is 09:00:00Z, i.e. T0 + 0.
        now = datetime(2026, 12, 19, 10, 0, 0, tzinfo=paris)  # == T0 + 24h
        with self.assertRaises(LockExpired):
            rate_for_settlement(self.lock.lock_id, now=now, store=self.store)


class SettleWithLockTests(unittest.TestCase):
    def setUp(self):
        self.store = LockStore()
        self.lock = lock_rate("EURUSD", now=T0, store=self.store)

    def test_settles_at_locked_rate_even_if_market_moves(self):
        with mock.patch.dict(quotes.REFERENCE_RATES, {"EURUSD": "1.2000"}):
            payment = settle(
                "100.00",
                lock_id=self.lock.lock_id,
                now=T0 + DAY - timedelta(seconds=1),
                store=self.store,
            )
        self.assertEqual(payment["posted_usd"], "107.18")  # 100.00 * 1.0718
        self.assertEqual(payment["receipt_usd"], "107.18")

    def test_expired_lock_refuses_settlement(self):
        with self.assertRaises(LockExpired):
            settle("100.00", lock_id=self.lock.lock_id, now=T0 + DAY, store=self.store)

    def test_lock_is_single_use(self):
        settle("100.00", lock_id=self.lock.lock_id, now=T0, store=self.store)
        with self.assertRaises(LockAlreadyUsed):
            settle("100.00", lock_id=self.lock.lock_id, now=T0, store=self.store)

    def test_failed_settlement_does_not_consume_the_lock(self):
        with self.assertRaises(Exception):
            settle("not-a-number", lock_id=self.lock.lock_id, now=T0, store=self.store)
        payment = settle("100.00", lock_id=self.lock.lock_id, now=T0, store=self.store)
        self.assertEqual(payment["posted_usd"], "107.18")

    def test_expired_attempt_does_not_consume_the_lock_state(self):
        with self.assertRaises(LockExpired):
            settle("100.00", lock_id=self.lock.lock_id, now=T0 + DAY, store=self.store)
        self.assertFalse(self.store.is_used(self.lock.lock_id))

    def test_unknown_lock_refuses_settlement(self):
        with self.assertRaises(LockNotFound):
            settle("100.00", lock_id="nope", now=T0, store=self.store)

    def test_receipt_matches_ledger_on_half_cent_with_lock(self):
        # 2.50 * 1.0700 = 2.675 exactly: a half cent, so ROUND_HALF_UP gives 2.68.
        with mock.patch.dict(quotes.REFERENCE_RATES, {"EURUSD": "1.0700"}):
            lock = lock_rate("EURUSD", now=T0, store=self.store)
        payment = settle("2.50", lock_id=lock.lock_id, now=T0, store=self.store)
        self.assertEqual(payment["posted_usd"], "2.68")
        self.assertEqual(payment["receipt_usd"], "2.68")


class SettleArgumentTests(unittest.TestCase):
    def setUp(self):
        self.store = LockStore()
        self.lock = lock_rate("EURUSD", now=T0, store=self.store)

    def test_both_rate_and_lock_is_an_error(self):
        with self.assertRaises(ValueError):
            settle("10.00", "1.10", lock_id=self.lock.lock_id, now=T0, store=self.store)

    def test_neither_rate_nor_lock_is_an_error(self):
        with self.assertRaises(ValueError):
            settle("10.00")

    def test_explicit_rate_path_is_unchanged(self):
        self.assertEqual(settle("25.00", "1.08")["posted_usd"], "27.00")

    def test_results_are_two_decimal_strings(self):
        payment = settle("100.00", lock_id=self.lock.lock_id, now=T0, store=self.store)
        for key in ("posted_usd", "receipt_usd"):
            self.assertIsInstance(payment[key], str)
            self.assertRegex(payment[key], r"^\d+\.\d{2}$")


if __name__ == "__main__":
    unittest.main()
