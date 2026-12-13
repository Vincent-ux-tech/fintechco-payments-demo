"""Checkout response for a validated quote."""
from .ledger import post_usd
from .receipt import receipt_total


def settle(eur: str, rate: str) -> dict:
    return {
        "posted_usd": post_usd(eur, rate),
        "receipt_usd": receipt_total(eur, rate),
    }
