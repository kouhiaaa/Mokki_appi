from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

CENTS_PER_EURO = 100


def parse_euros_to_cents(raw: str) -> int:
    """Parse a user-entered euro amount (e.g. "12.50" from a number input,
    or "12,50" if ever typed by hand) into integer cents. Raises ValueError
    on anything that isn't a positive amount, so callers can handle it the
    same way as every other business-rule ValueError in this app."""
    cleaned = raw.strip().replace(",", ".")
    try:
        value = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError("Amount must be a valid number") from exc
    cents = int((value * CENTS_PER_EURO).quantize(Decimal("1"), rounding=ROUND_HALF_UP))
    if cents <= 0:
        raise ValueError("Amount must be positive")
    return cents


def format_cents_as_euros(cents: int) -> str:
    return f"{cents / CENTS_PER_EURO:.2f}"
