"""Customer-facing amount for the new digital receipt.

The receipt must show exactly the ledger posting, so it reuses the ledger's
conversion and rounding rather than computing its own.
"""
from .ledger import post_usd


def receipt_total(eur: str, rate: str) -> str:
    return post_usd(eur, rate)
