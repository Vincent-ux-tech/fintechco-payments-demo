"""Customer-facing amount for the new digital receipt."""
from .ledger import post_usd


def receipt_total(eur: str, rate: str) -> str:
    """Return the amount shown to the customer.

    The ledger posting is authoritative and the receipt must be identical to it,
    so the receipt reuses the ledger's single Decimal, ROUND_HALF_UP rounding
    rather than converting or rounding again.
    """
    return post_usd(eur, rate)
