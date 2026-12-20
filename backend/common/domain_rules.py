"""Pure business rules shared by API services and unit tests."""

from __future__ import annotations

MAX_CART_QUANTITY = 10
PAYMENT_RECONCILIATION_DELAYS_MINUTES = (0, 1, 5, 15, 30)
TERMINAL_NEGATIVE_PAYMENT_STATES = frozenset({"failed", "expired"})
_DIGIT_TRANSLATION = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def normalize_digits(value: str) -> str:
    return str(value).translate(_DIGIT_TRANSLATION)


def validate_quantity(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError("Quantity must be an integer.")
    if not 1 <= value <= MAX_CART_QUANTITY:
        raise ValueError(f"Quantity must be between 1 and {MAX_CART_QUANTITY}.")
    return value


def can_release_inventory(payment_states: list[str] | tuple[str, ...]) -> bool:
    """A hold is releasable only after every payment attempt is terminal negative."""
    return all(state in TERMINAL_NEGATIVE_PAYMENT_STATES for state in payment_states)


MAX_PAYMENT_ATTEMPTS = 3
ORDER_TRANSITIONS = {
    "pending_payment": frozenset({"processing", "expired", "cancelled"}),
    "processing": frozenset({"shipped"}),
    "shipped": frozenset({"delivered"}),
    "delivered": frozenset(),
    "expired": frozenset(),
    "cancelled": frozenset(),
}


def is_order_transition_allowed(
    current: str, target: str, *, payment_verified: bool
) -> bool:
    if target not in ORDER_TRANSITIONS.get(current, frozenset()):
        return False
    if target == "processing" and not payment_verified:
        return False
    return True


def validate_payment_attempt_number(value: object) -> bool:
    return (
        isinstance(value, int)
        and not isinstance(value, bool)
        and 1 <= value <= MAX_PAYMENT_ATTEMPTS
    )
