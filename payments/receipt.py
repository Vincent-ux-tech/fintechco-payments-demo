"""Customer-facing amount for the new digital receipt."""
from decimal import Decimal


def receipt_total(eur: str, rate: str) -> str:
    total = Decimal(eur) * Decimal(rate)
    return f"{float(total):.2f}"
