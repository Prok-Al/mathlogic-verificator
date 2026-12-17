from fractions import Fraction

import pytest

from core.interpreter.values import format_value, parse_value
from core.lang.models import Type
from core.solvers.models import Value


@pytest.mark.parametrize(
    ("kind", "text", "value", "formatted"),
    [
        (Type.INT, " -5 ", -5, "-5"),
        (Type.INT, "+42", 42, "42"),
        (Type.RAT, " 3 / 4 ", Fraction(3, 4), "3/4"),
        (Type.RAT, "-2", Fraction(-2), "-2"),
        (Type.RAT, "0.5", Fraction(1, 2), "1/2"),
        (Type.RAT, "-4/6", Fraction(-2, 3), "-2/3"),
        (
            Type.RAT,
            "0.1234567890123456789",
            Fraction(1234567890123456789, 10**19),
            "1234567890123456789/10000000000000000000",
        ),
        (Type.BOOL, "true", True, "true"),
        (Type.BOOL, "false", False, "false"),
        (Type.BOOL, "истина", True, "true"),
        (Type.BOOL, " ложь ", False, "false"),
        (Type.POLY, "[1,0, -2]", [1, 0, -2], "[1, 0, -2]"),
        (Type.POLY, "[  ]", [], "[]"),
    ],
)
def test_round_trip(kind: Type, text: str, value: Value, formatted: str) -> None:
    result = parse_value(text, kind)
    assert type(result) is type(value)
    assert result == value
    assert format_value(result) == formatted
    assert parse_value(formatted, kind) == result


@pytest.mark.parametrize(
    ("kind", "text"),
    [
        (Type.BOOL, "1"),
        (Type.BOOL, "yes"),
        (Type.INT, "1.5"),
        (Type.INT, ""),
        (Type.RAT, "3/0"),
        (Type.RAT, "1/2/3"),
        (Type.RAT, "nan"),
        (Type.RAT, "0.2/3"),
        (Type.POLY, "1, 2"),
        (Type.POLY, "[1,,2]"),
        (Type.POLY, "[1,]"),
        (Type.POLY, "[0.5]"),
        (Type.POLY, "[true]"),
        (Type.POLY, "[[1]]"),
    ],
)
def test_bad_argument_is_a_localized_value_error(kind: Type, text: str) -> None:
    with pytest.raises(ValueError, match=r"[А-Яа-я]"):
        parse_value(text, kind)


def test_values_beyond_python_decimal_string_limit() -> None:
    digits = "1" + "0" * 5000
    for kind, text in [
        (Type.INT, f"-{digits}"),
        (Type.RAT, f"{digits}/3"),
        (Type.POLY, f"[{digits}]"),
    ]:
        assert format_value(parse_value(text, kind)) == text
    assert parse_value(f"{digits}.5", Type.RAT) == Fraction(2 * 10**5000 + 1, 2)
