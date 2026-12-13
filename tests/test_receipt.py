import unittest

from payments.checkout import settle


class ReceiptTests(unittest.TestCase):
    def test_receipt_uses_two_places(self):
        self.assertEqual(settle("80.00", "1.10")["receipt_usd"], "88.00")

    def test_receipt_agrees_with_posting(self):
        payment = settle("15.25", "1.135")
        self.assertEqual(payment["receipt_usd"], payment["posted_usd"])

    def test_receipt_rounds_half_cent_up_like_the_ledger(self):
        # 125.00 * 1.0718 = 133.975 exactly: the ledger posts 133.98.
        payment = settle("125.00", "1.0718")
        self.assertEqual(payment["posted_usd"], "133.98")
        self.assertEqual(payment["receipt_usd"], "133.98")

    def test_half_cent_2675_rounds_up_not_down_through_float(self):
        # 2.50 * 1.07 = 2.675 exactly. Half-up and half-even both give 2.68;
        # the old float path gave 2.67 (binary 2.675 is just below the half).
        payment = settle("2.50", "1.07")
        self.assertEqual(payment["posted_usd"], "2.68")
        self.assertEqual(payment["receipt_usd"], "2.68")

    def test_half_cent_2665_rounds_half_up_not_half_even(self):
        # 2.50 * 1.066 = 2.665 exactly. Half-up gives 2.67; half-even would
        # give 2.66. This pins the rounding mode for posting and receipt.
        payment = settle("2.50", "1.066")
        self.assertEqual(payment["posted_usd"], "2.67")
        self.assertEqual(payment["receipt_usd"], "2.67")

    def test_receipt_half_cent_small_amount(self):
        # 1.00 * 1.005 = 1.005 exactly: round half up to 1.01.
        payment = settle("1.00", "1.005")
        self.assertEqual(payment["receipt_usd"], "1.01")
        self.assertEqual(payment["receipt_usd"], payment["posted_usd"])
