import unittest

from payments.checkout import settle


class SettlementTests(unittest.TestCase):
    def test_exact_cents(self):
        self.assertEqual(settle("25.00", "1.08")["posted_usd"], "27.00")

    def test_fractional_cent(self):
        self.assertEqual(settle("10.00", "1.0718")["posted_usd"], "10.72")

    def test_whole_dollars(self):
        self.assertEqual(settle("100.00", "1")["posted_usd"], "100.00")
