def validate_rial_amount(amount: int) -> int:
    if (
        isinstance(amount, bool)
        or not isinstance(amount, int)
        or amount < 0
        or amount % 10
    ):
        raise ValueError("Amount must be a non-negative integer multiple of 10 Rial.")
    return amount


def rial_to_toman(amount: int) -> int:
    return validate_rial_amount(amount) // 10


def format_toman(amount: int) -> str:
    return f"{rial_to_toman(amount):,} تومان"
