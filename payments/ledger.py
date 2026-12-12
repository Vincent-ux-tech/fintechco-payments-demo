"""Record the USD posting of a EUR payment."""
from decimal import Decimal, ROUND_HALF_UP


def post_usd(eur: str, rate: str) -> str:
    converted = Decimal(eur) * Decimal(rate)
    cents = converted.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return format(cents, ".2f")
