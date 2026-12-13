import unittest

from payments.quotes import UnknownPair, get_quote


class QuoteTests(unittest.TestCase):
    def test_known_pair_is_deterministic(self):
        self.assertEqual(get_quote("EURUSD"), "1.0718")
        self.assertEqual(get_quote("eur/usd"), "1.0718")

    def test_unknown_pair_is_rejected(self):
        with self.assertRaises(UnknownPair):
            get_quote("EURJPY")
