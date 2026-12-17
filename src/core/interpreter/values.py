import re
from decimal import Decimal
from fractions import Fraction
from typing import assert_never

from core.lang.models import Type
from core.solvers.models import Value

_INTEGER = re.compile(r"[+-]?[0-9]+")
_DECIMAL = re.compile(r"[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)")
_BOOLEANS = {"true": True, "false": False, "истина": True, "ложь": False}


def _integer(text: str) -> int:
    if _INTEGER.fullmatch(text):
        return int(Decimal(text))
    raise ValueError("Ожидалось целое число")


def parse_value(text: str, type: Type) -> Value:
    """Parse a typed argument without rounding rational values.

    Args:
        text: Value entered by the user.
        type: Declared parameter type.

    Returns:
        The corresponding interpreter value.

    Raises:
        ValueError: If the input is malformed or the denominator is zero.
    """
    text = text.strip()
    match type:
        case Type.INT:
            return _integer(text)
        case Type.RAT:
            if _DECIMAL.fullmatch(text):
                return Fraction(Decimal(text))
            if "/" in text:
                numerator, denominator = text.split("/", 1)
                a, b = _integer(numerator.strip()), _integer(denominator.strip())
                if b == 0:
                    raise ValueError("Знаменатель дроби не может быть нулём")
                return Fraction(a, b)
            raise ValueError("Ожидалось рациональное число, например 3/4 или 0.5")
        case Type.BOOL:
            word = text.casefold()
            if word not in _BOOLEANS:
                raise ValueError("Ожидалось true, false, истина или ложь")
            return _BOOLEANS[word]
        case Type.POLY:
            if not (text.startswith("[") and text.endswith("]")):
                raise ValueError("Ожидался список коэффициентов, например [1, 0, -2]")
            coefficients = text[1:-1].strip()
            if not coefficients:
                return []
            return [_integer(item.strip()) for item in coefficients.split(",")]
        case _:
            assert_never(type)


def format_value(value: Value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, list):
        return "[" + ", ".join(str(Decimal(item)) for item in value) + "]"
    if isinstance(value, Fraction):
        if value.denominator != 1:
            return f"{Decimal(value.numerator)}/{Decimal(value.denominator)}"
        value = value.numerator
    return str(Decimal(value))
