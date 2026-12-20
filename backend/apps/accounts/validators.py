import re

from common.domain_rules import normalize_digits


def normalize_iranian_mobile(value: str) -> str:
    value = normalize_digits(value)
    value = re.sub(r"[\s()-]", "", value)
    if value.startswith("0098"):
        value = "+" + value[2:]
    elif value.startswith("98"):
        value = "+" + value
    elif value.startswith("0"):
        value = "+98" + value[1:]
    if not re.fullmatch(r"\+989\d{9}", value):
        raise ValueError("شماره موبایل معتبر ایران وارد کنید.")
    return value
