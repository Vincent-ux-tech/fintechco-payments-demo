"""Indicative FX quotes for checkout.

Synthetic and deterministic: rates come from a fixed reference table, so the
service makes no network calls. A real deployment would call the FX provider.
Rates are base-ten strings, quoted as units of the second currency per unit of
the first (EURUSD = USD per EUR), with up to six decimals.
"""

REFERENCE_RATES = {
    "EURUSD": "1.0718",
    "GBPUSD": "1.2650",
    "EURGBP": "0.8473",
}


class UnknownPair(ValueError):
    """Raised when no quote exists for the requested currency pair."""


def get_quote(pair: str) -> str:
    """Return the current indicative rate for a pair such as "EURUSD"."""
    key = pair.replace("/", "").upper()
    try:
        return REFERENCE_RATES[key]
    except KeyError:
        raise UnknownPair(f"No quote for {pair!r}") from None
