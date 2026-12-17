from fractions import Fraction
from itertools import product

import pytest

from core.interpreter.evaluator import Evaluator
from core.interpreter.exceptions import RuntimeFault
from core.lang.builders import FALSE, TRUE
from core.lang.models import (
    BinaryOp,
    BoolLit,
    Builtin,
    Call,
    Expr,
    Index,
    IntLit,
    Quantified,
    Quantifier,
    Span,
    Store,
    Type,
    UnaryOp,
    UnaryOperator,
    Var,
)
from core.lang.models import BinaryOperator as Op
from core.solvers.models import Value

LINE = Span(7, 4, 7, 10)
ZERO = IntLit(0)
ONE = IntLit(1)
K = Var("k")


def test_euclidean_division_for_both_signs() -> None:
    evaluator = Evaluator({}, 1)
    for a, b in product(range(-20, 21), range(-9, 10)):
        if not b:
            continue
        quotient = evaluator.evaluate(BinaryOp(Op.INT_DIV, IntLit(a), IntLit(b)))
        remainder = evaluator.evaluate(BinaryOp(Op.MOD, IntLit(a), IntLit(b)))
        assert isinstance(quotient, int)
        assert isinstance(remainder, int)
        assert a == b * quotient + remainder
        assert 0 <= remainder < abs(b)


@pytest.mark.parametrize("op", [Op.DIV, Op.INT_DIV, Op.MOD])
def test_zero_divisor(op: Op) -> None:
    with pytest.raises(RuntimeFault, match="Деление на ноль") as error:
        Evaluator({}, 1).evaluate(BinaryOp(op, ONE, ZERO, span=LINE))
    assert error.value.diagnostics[0].span == LINE


@pytest.mark.parametrize(("n", "expected"), [(-1, []), (0, []), (3, [0, 0, 0])])
def test_zeros(n: int, expected: list[int]) -> None:
    assert Evaluator({}, 1).evaluate(Call(Builtin.ZEROS, (IntLit(n),))) == expected


@pytest.mark.parametrize("index", [-1, 2])
def test_invalid_read(index: int) -> None:
    with pytest.raises(RuntimeFault, match="за границы") as error:
        Evaluator({"p": [1, 2]}, 1).evaluate(Index(Var("p"), IntLit(index), span=LINE))
    assert error.value.diagnostics[0].span == LINE


def test_store_is_functional() -> None:
    poly = [8, 2]
    updated = Evaluator({"p": poly}, 1).evaluate(Store(Var("p"), ONE, ZERO))
    assert updated == [8, 0]
    assert poly == [8, 2]


def test_builtins_and_rational_arithmetic() -> None:
    evaluator = Evaluator({"x": Fraction(2, 3)}, 1)
    absolute = Call(Builtin.ABS, (UnaryOp(UnaryOperator.NEG, IntLit(12)),))
    assert evaluator.evaluate(Call(Builtin.GCD, (absolute, IntLit(18)))) == 6
    half = BinaryOp(Op.DIV, ONE, IntLit(2))
    assert evaluator.evaluate(BinaryOp(Op.DIV, Var("x"), half)) == Fraction(4, 3)
    assert evaluator.evaluate(BinaryOp(Op.SUB, Var("x"), half)) == Fraction(1, 6)
    assert evaluator.evaluate(BinaryOp(Op.MUL, Var("x"), IntLit(3))) == 2


def test_logical_operators() -> None:
    evaluator = Evaluator({}, 1)
    for a, b in product([True, False], repeat=2):
        expected = {
            Op.AND: a and b,
            Op.OR: a or b,
            Op.IMPLIES: not a or b,
            Op.IFF: a == b,
            Op.EQ: a == b,
            Op.NE: a != b,
        }
        for op, value in expected.items():
            assert evaluator.evaluate(BinaryOp(op, BoolLit(a), BoolLit(b))) is value
        assert evaluator.evaluate(UnaryOp(UnaryOperator.NOT, BoolLit(a))) is (not a)


@pytest.mark.parametrize(
    ("op", "guard", "expected"),
    [(Op.AND, FALSE, False), (Op.OR, TRUE, True), (Op.IMPLIES, FALSE, True)],
)
def test_untaken_operands_are_not_read(op: Op, guard: BoolLit, expected: bool) -> None:
    impossible = BinaryOp(Op.EQ, Index(Var("p"), ZERO), ONE)
    assert Evaluator({"p": []}, 1).evaluate(BinaryOp(op, guard, impossible)) is expected


@pytest.mark.parametrize(
    ("state", "base", "radius"),
    [({}, 0, 0), ({}, 4, 4), ({"x": -7}, 1, 7), ({"p": [99, 0, -6]}, 2, 3)],
)
def test_quantifiers_include_exactly_the_bounded_domain(
    state: dict[str, Value], base: int, radius: int
) -> None:
    evaluator = Evaluator(state, base)
    for endpoint in (-radius, radius, radius + 1):
        eq = BinaryOp(Op.EQ, K, IntLit(endpoint))
        exists = Quantified(Quantifier.EXISTS, "k", Type.INT, eq)
        assert evaluator.evaluate(exists) is (abs(endpoint) <= radius)
    bound = BinaryOp(Op.LE, Call(Builtin.ABS, (K,)), IntLit(radius))
    assert evaluator.evaluate(Quantified(Quantifier.FORALL, "k", Type.INT, bound)) is True


def test_quantifier_limit_counts_actual_iterations_across_checks() -> None:
    evaluator = Evaluator({}, 10**9, max_iterations=2)
    decisive = Quantified(Quantifier.EXISTS, "i", Type.INT, TRUE)
    assert evaluator.evaluate(decisive) is True
    assert evaluator.evaluate(decisive) is True
    with pytest.raises(RuntimeFault, match="лимит перебора") as error:
        evaluator.evaluate(Quantified(Quantifier.FORALL, "k", Type.INT, TRUE, span=LINE))
    assert error.value.diagnostics[0].span == LINE


def test_nested_quantifiers_restore_shadowed_bindings_and_short_circuit() -> None:
    evaluator = Evaluator({}, 2)
    inner = Quantified(Quantifier.EXISTS, "k", Type.INT, BinaryOp(Op.EQ, K, ZERO))
    body = BinaryOp(Op.AND, inner, BinaryOp(Op.EQ, K, ZERO))
    assert evaluator.evaluate(Quantified(Quantifier.FORALL, "k", Type.INT, body)) is False
    assert evaluator.state == {}
    first = BinaryOp(Op.EQ, K, IntLit(-2))
    unsafe = BinaryOp(Op.OR, first, Var("missing"))
    assert evaluator.evaluate(Quantified(Quantifier.EXISTS, "k", Type.INT, unsafe)) is True


def test_deep_expression_does_not_depend_on_python_recursion_limit() -> None:
    expr: Expr = ZERO
    for _ in range(1500):
        expr = BinaryOp(Op.ADD, expr, ONE)
    assert Evaluator({}, 1).evaluate(expr) == 1500
