"""Customer-facing amount for the new digital receipt."""
from .ledger import post_usd


def receipt_total(eur: str, rate: str) -> str:
    """Return the USD amount shown to the customer.

    The ledger posting is authoritative, and the contract requires the receipt
    to show exactly the posted amount, so the receipt reuses it rather than
    converting on its own.
    """
    return post_usd(eur, rate)
