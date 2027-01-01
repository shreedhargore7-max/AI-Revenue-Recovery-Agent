"""Rupee <-> paise conversion.

The whole app works in rupees. Razorpay's API works in paise, so amounts are
converted in exactly two places: when a payment is read from Razorpay, and
when a write tool is called (`app/agent/mcp_tools.py`).
"""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP


def rupees_to_paise(amount) -> int:
    try:
        value = Decimal(str(amount))
    except InvalidOperation as error:
        raise ValueError(f"Amount must be a number, got {amount!r}.") from error
    if not value.is_finite() or value <= 0:
        raise ValueError("Amount must be greater than zero.")
    return int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def paise_to_rupees(amount) -> float:
    return float(Decimal(str(amount)) / 100)
