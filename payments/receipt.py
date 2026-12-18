"""Customer-facing amount for the new digital receipt.

The receipt shows the ledger posting itself, never a recomputed amount, so the
customer sees exactly what was posted (accounting contract in CLAUDE.md).
"""
from .ledger import post_usd


def receipt_total(eur: str, rate: str) -> str:
    return post_usd(eur, rate)
