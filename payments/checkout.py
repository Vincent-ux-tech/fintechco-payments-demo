"""Checkout response for a validated quote."""
from .ledger import post_usd


def settle(eur: str, rate: str) -> dict:
    return {"posted_usd": post_usd(eur, rate)}
