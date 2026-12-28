"""Pure value-normalization primitives for the Amazon online service.

This module deliberately has no database, network, logging, or mutable global
state dependencies.
"""

from datetime import date, datetime
from decimal import Decimal, InvalidOperation


def normalize_cell_value(value):
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    if isinstance(value, date):
        return value.strftime("%Y-%m-%d")
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip()


def to_decimal_value(value: str):
    if value == "":
        return None
    try:
        return Decimal(value.replace(",", ""))
    except (InvalidOperation, ValueError):
        return None


def to_int_value(value: str):
    if value == "":
        return None
    try:
        number = Decimal(value.replace(",", ""))
        return int(number)
    except (InvalidOperation, ValueError):
        return None


def is_valid_asin_value(value: str) -> bool:
    return len(value) == 10 and value.startswith("B")


def normalize_asin_value_impl(value, validator) -> str:
    asin = str(value or "").strip().upper()
    return asin if validator(asin) else ""
