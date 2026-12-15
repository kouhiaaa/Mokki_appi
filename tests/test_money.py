import pytest

from app.money import format_cents_as_euros, parse_euros_to_cents


@pytest.mark.parametrize(
    "raw,expected_cents",
    [("12.50", 1250), ("12,50", 1250), ("0.01", 1), ("40", 4000)],
)
def test_parse_euros_to_cents_accepts_dot_and_comma(raw, expected_cents):
    assert parse_euros_to_cents(raw) == expected_cents


@pytest.mark.parametrize("raw", ["0", "-5", "0.00", "not a number", ""])
def test_parse_euros_to_cents_rejects_non_positive_and_invalid(raw):
    with pytest.raises(ValueError):
        parse_euros_to_cents(raw)


def test_format_cents_as_euros():
    assert format_cents_as_euros(1250) == "12.50"
    assert format_cents_as_euros(1) == "0.01"
