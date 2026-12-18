import unittest

from payments.checkout import settle


class ReceiptTests(unittest.TestCase):
    def test_receipt_uses_two_places(self):
        self.assertEqual(settle("80.00", "1.10")["receipt_usd"], "88.00")

    def test_receipt_agrees_with_posting(self):
        payment = settle("15.25", "1.135")
        self.assertEqual(payment["receipt_usd"], payment["posted_usd"])

    def test_receipt_matches_posting_on_half_cent_ties(self):
        # Exact products ending in half a cent: the ledger rounds up, so the
        # receipt must show the same amount, not one cent less.
        cases = [
            ("125.00", "1.0718", "133.98"),  # 133.975 at the EURUSD reference rate
            ("10.00", "1.0725", "10.73"),    # 10.725
            ("1.00", "1.005", "1.01"),       # 1.005
            ("0.125", "1", "0.13"),          # 0.125 is exact in binary floating point
        ]
        for eur, rate, expected in cases:
            with self.subTest(eur=eur, rate=rate):
                payment = settle(eur, rate)
                self.assertEqual(payment["posted_usd"], expected)
                self.assertEqual(payment["receipt_usd"], expected)

    def test_receipt_matches_posting_across_amounts(self):
        # Every amount from EUR 0.01 to 1,000.00 at the reference rate.
        for cents in range(1, 100_001):
            eur = f"{cents // 100}.{cents % 100:02d}"
            payment = settle(eur, "1.0718")
            if payment["receipt_usd"] != payment["posted_usd"]:
                self.fail(f"EUR {eur}: receipt {payment['receipt_usd']} "
                          f"!= posting {payment['posted_usd']}")
