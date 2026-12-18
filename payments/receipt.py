"""Customer-facing amount for the new digital receipt."""
from .ledger import post_usd


def receipt_total(eur: str, rate: str) -> str:
    # The ledger is authoritative: the receipt shows exactly the posted amount.
    return post_usd(eur, rate)
