import unittest

from payments.checkout import settle
from payments.receipt import receipt_total


class ReceiptTests(unittest.TestCase):
    def test_receipt_uses_two_places(self):
        self.assertEqual(settle("80.00", "1.10")["receipt_usd"], "88.00")

    def test_receipt_agrees_with_posting(self):
        payment = settle("15.25", "1.135")
        self.assertEqual(payment["receipt_usd"], payment["posted_usd"])


class ReceiptHalfCentRegressionTests(unittest.TestCase):
    """The receipt rounded a float, so half cents could round down and
    disagree with the ledger. These amounts land exactly on half a cent."""

    HALF_CENT_CASES = [
        # (eur, rate, expected USD): exact product in the comment
        ("2.50", "1.07", "2.68"),       # 2.675
        ("2.50", "1.066", "2.67"),      # 2.665
        ("125.00", "1.0718", "133.98"),  # 133.975
    ]

    def test_half_cent_rounds_up_on_receipt(self):
        for eur, rate, expected in self.HALF_CENT_CASES:
            with self.subTest(eur=eur, rate=rate):
                self.assertEqual(receipt_total(eur, rate), expected)

    def test_half_cent_receipt_matches_posting(self):
        for eur, rate, expected in self.HALF_CENT_CASES:
            with self.subTest(eur=eur, rate=rate):
                payment = settle(eur, rate)
                self.assertEqual(payment["posted_usd"], expected)
                self.assertEqual(payment["receipt_usd"], payment["posted_usd"])

    def test_receipt_matches_posting_for_every_cent(self):
        # EUR 0.01 to 200.00 at rates that produce many half-cent products.
        for rate in ("1.0718", "1.0725", "1.135"):
            for cents in range(1, 20001):
                eur = f"{cents // 100}.{cents % 100:02d}"
                payment = settle(eur, rate)
                if payment["receipt_usd"] != payment["posted_usd"]:
                    self.fail(
                        f"EUR {eur} at {rate}: receipt {payment['receipt_usd']} "
                        f"!= posted {payment['posted_usd']}"
                    )


if __name__ == "__main__":
    unittest.main()
