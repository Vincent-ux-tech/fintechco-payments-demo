import unittest

from payments.checkout import settle


class ReceiptTests(unittest.TestCase):
    def test_receipt_uses_two_places(self):
        self.assertEqual(settle("80.00", "1.10")["receipt_usd"], "88.00")

    def test_half_cent_rounds_up_like_the_ledger(self):
        # 2.50 * 1.0700 = 2.675 exactly; float(2.675) is 2.67499999...
        payment = settle("2.50", "1.0700")
        self.assertEqual(payment["posted_usd"], "2.68")
        self.assertEqual(payment["receipt_usd"], "2.68")

    def test_receipt_equals_posting_on_half_cent_cases(self):
        cases = [
            ("0.05", "1.1", "0.06"),
            ("1.15", "1", "1.15"),
            ("10.00", "1.0005", "10.01"),
            ("2.50", "1.0700", "2.68"),
            ("0.25", "1.1", "0.28"),
        ]
        for eur, rate, expected in cases:
            with self.subTest(eur=eur, rate=rate):
                payment = settle(eur, rate)
                self.assertEqual(payment["posted_usd"], expected)
                self.assertEqual(payment["receipt_usd"], payment["posted_usd"])

    def test_receipt_agrees_with_posting(self):
        payment = settle("15.25", "1.135")
        self.assertEqual(payment["receipt_usd"], payment["posted_usd"])
