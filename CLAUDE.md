# fintechco-payments

FinTechCo's cross-border payment service: customers pay in EUR, merchants are
settled in USD. Python 3.9+, standard library only, no network calls.

## Layout

- `payments/ledger.py`: the USD posting of a EUR payment. **The ledger is authoritative.**
- `payments/checkout.py`: the checkout response (posted amount and receipt amount).
- `payments/receipt.py`: the customer-facing amount on digital receipts (the ledger posting itself).
- `payments/quotes.py`: indicative FX quotes (synthetic, deterministic table).
- `payments/rate_lock.py`: 24-hour EURUSD rate locks (single use, refused at expiry); `checkout.settle_locked` settles at a locked rate.
- `tests/`: unit tests. `docs/runbooks/`: operational runbooks.

## Accounting contract

- Multiply the EUR amount by the quoted rate and round **once** to US cents.
- At half a cent, round up (`Decimal`, `ROUND_HALF_UP`). The ledger posting is authoritative.
- Any amount shown to the customer must be **identical** to the ledger posting,
  including two digits after the decimal point.
- Money is never handled as `float`.

## Commands

- Run the tests: `python3 -m unittest -v`

## Conventions

- Small pull requests, one concern each.
- Every bug fix comes with a regression test that fails before the fix.
- Never commit secrets.
- Nothing is deployed from a workstation: changes ship through a reviewed PR and CI.
