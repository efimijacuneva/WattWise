import math


def rounded(value: float | None, digits: int = 3) -> float | None:
    """Round for API output; NaN/inf become None so responses stay valid JSON."""
    if value is None or not math.isfinite(value):
        return None
    return round(float(value), digits)


def rounded_required(value: float, digits: int = 3) -> float:
    result = rounded(value, digits)
    if result is None:
        raise ValueError(f"Expected a finite number, got {value!r}")
    return result
