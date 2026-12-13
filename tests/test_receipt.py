import unittest

from payments.checkout import settle


class ReceiptTests(unittest.TestCase):
    def test_receipt_uses_two_places(self):
        self.assertEqual(settle("80.00", "1.10")["receipt_usd"], "88.00")

    def test_receipt_agrees_with_posting(self):
        payment = settle("15.25", "1.135")
        self.assertEqual(payment["receipt_usd"], payment["posted_usd"])

    def test_half_cent_rounds_up_on_receipt(self):
        # 3.00 * 1.135 = 3.405 exactly: the posting rounds half up to 3.41,
        # and the customer must see the same amount.
        payment = settle("3.00", "1.135")
        self.assertEqual(payment["posted_usd"], "3.41")
        self.assertEqual(payment["receipt_usd"], "3.41")

    def test_half_cent_on_odd_digit_rounds_up(self):
        # 2.50 * 1.07 = 2.675 exactly. Half-up and half-even both give 2.68,
        # but the old float receipt showed 2.67 (2.675 is 2.67499... as a float).
        payment = settle("2.50", "1.07")
        self.assertEqual(payment["posted_usd"], "2.68")
        self.assertEqual(payment["receipt_usd"], "2.68")

    def test_half_cent_on_even_digit_rounds_up_not_to_even(self):
        # 2.50 * 1.066 = 2.665 exactly. Half-up gives 2.67; half-even (the
        # Decimal default and "banker's rounding") would give 2.66.
        payment = settle("2.50", "1.066")
        self.assertEqual(payment["posted_usd"], "2.67")
        self.assertEqual(payment["receipt_usd"], "2.67")

    def test_receipt_matches_posting_on_other_half_cents(self):
        cases = [
            ("1.00", "1.005", "1.01"),
            ("6.00", "1.0725", "6.44"),
            ("9.00", "1.135", "10.22"),
        ]
        for eur, rate, expected in cases:
            with self.subTest(eur=eur, rate=rate):
                payment = settle(eur, rate)
                self.assertEqual(payment["posted_usd"], expected)
                self.assertEqual(payment["receipt_usd"], expected)
