"""Exact ordering units for stored binary64 scores."""


def score_units(score: float) -> int:
    """Represent a finite score in units of the smallest binary64 subnormal."""
    numerator, denominator = float(score).as_integer_ratio()
    return numerator << (1075 - denominator.bit_length())
