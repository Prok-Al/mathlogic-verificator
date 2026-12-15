from itertools import product

import pytest
import z3

from core.lang.builders import FALSE, TRUE, conjoin, implies, negate
from core.lang.models import (
    BinaryOp,
    BoolLit,
    Expr,
    IntLit,
    Quantified,
    Quantifier,
    Type,
    UnaryOp,
    UnaryOperator,
    Var,
)
from core.lang.models import BinaryOperator as Op
from core.vc.simplifier import simplify
from core.wp.substitution import free_vars

a, b = Var("a"), Var("b")


@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        (negate(negate(a)), a),
        (negate(FALSE), TRUE),
        (implies(a, TRUE), TRUE),
        (implies(FALSE, a), TRUE),
        (implies(TRUE, a), a),
        (implies(a, FALSE), negate(a)),
        (BinaryOp(Op.IFF, FALSE, a), negate(a)),
        (BinaryOp(Op.IFF, a, TRUE), a),
        (conjoin([a, TRUE, conjoin([b, a])]), conjoin([a, b])),
        (conjoin([a, b, FALSE]), FALSE),
        (BinaryOp(Op.OR, a, BinaryOp(Op.OR, b, FALSE)), BinaryOp(Op.OR, a, b)),
        (BinaryOp(Op.OR, TRUE, b), TRUE),
    ],
)
def test_boolean_reductions(expr: Expr, expected: Expr) -> None:
    assert simplify(expr) == expected


def test_equal_branches_with_distinct_nodes() -> None:
    yes = implies(negate(a), negate(b))
    no = implies(negate(negate(a)), negate(b))
    assert simplify(conjoin([yes, no])) == negate(b)


def test_different_branches_or_unrelated_guards_keep_their_conditions() -> None:
    yes = implies(negate(a), b)
    for no in (implies(negate(negate(a)), negate(b)), implies(negate(negate(b)), b)):
        formula = conjoin([yes, no])
        reduced = simplify(formula)
        for x, y in product((False, True), repeat=2):
            values = {"a": x, "b": y}
            assert evaluate(formula, values) == evaluate(reduced, values)


def evaluate(expr: Expr, values: dict[str, bool]) -> bool:
    match expr:
        case Var(name):
            return values[name]
        case BoolLit(value):
            return value
        case UnaryOp(UnaryOperator.NOT, arg):
            return not evaluate(arg, values)
        case BinaryOp(op, left, right):
            x, y = evaluate(left, values), evaluate(right, values)
            return {Op.AND: x and y, Op.OR: x or y, Op.IMPLIES: not x or y, Op.IFF: x == y}[op]
        case _:
            raise AssertionError(expr)


def test_truth_tables() -> None:
    ops = (Op.AND, Op.OR, Op.IMPLIES, Op.IFF)
    operands = (a, b, TRUE, FALSE, negate(a), negate(negate(b)), implies(a, b), conjoin([a, b]))
    for op, left, right in product(ops, operands, operands):
        formula = BinaryOp(op, left, right)
        reduced = simplify(formula)
        assert simplify(reduced) == reduced
        for x, y in product((False, True), repeat=2):
            values = {"a": x, "b": y}
            assert evaluate(formula, values) == evaluate(reduced, values)


def as_z3(expr: Expr) -> z3.ExprRef:
    match expr:
        case Quantified(q, name, _, body):
            quantifier = z3.ForAll if q is Quantifier.FORALL else z3.Exists
            return quantifier([z3.Int(name)], as_z3(body))
        case Var(name):
            return z3.Int(name)
        case IntLit(value):
            return z3.IntVal(value)
        case BoolLit(value):
            return z3.BoolVal(value)
        case UnaryOp(UnaryOperator.NOT, arg):
            return z3.Not(as_z3(arg))
        case BinaryOp(op, left, right):
            x, y = as_z3(left), as_z3(right)
            match op:
                case Op.ADD:
                    return x + y
                case Op.LT:
                    return x < y
                case Op.AND:
                    return z3.And(x, y)
                case Op.OR:
                    return z3.Or(x, y)
                case Op.IMPLIES:
                    return z3.Implies(x, y)
                case Op.IFF:
                    return x == y
    raise AssertionError(expr)


def test_arithmetic_equivalence_in_z3() -> None:
    less = BinaryOp(Op.LT, a, b)
    next_less = BinaryOp(Op.LT, BinaryOp(Op.ADD, a, IntLit(1)), b)
    formulas = [
        implies(conjoin([next_less, less, next_less]), BinaryOp(Op.OR, FALSE, less)),
        BinaryOp(Op.IFF, negate(negate(less)), implies(next_less, FALSE)),
        implies(less, conjoin([TRUE, next_less, next_less])),
    ]
    for formula in formulas:
        solver = z3.Solver()
        solver.add(as_z3(formula) != as_z3(simplify(formula)))
        assert solver.check() == z3.unsat


def equivalent(original: Expr, expected: Expr) -> None:
    result = simplify(original)
    assert result == expected
    assert free_vars(result) == free_vars(original)
    solver = z3.Solver()
    solver.set(timeout=3000)
    solver.add(as_z3(original) != as_z3(result))
    assert solver.check() == z3.unsat


@pytest.mark.parametrize("op", [Op.AND, Op.OR, Op.IMPLIES])
@pytest.mark.parametrize("quantifier", list(Quantifier))
@pytest.mark.parametrize("on_left", [False, True])
def test_quantifier_polarity(op: Op, quantifier: Quantifier, on_left: bool) -> None:
    body = BinaryOp(Op.LT, Var("k"), a)
    quantified = Quantified(quantifier, "k", Type.INT, body)
    independent = BinaryOp(Op.LT, a, b)
    original = (
        BinaryOp(op, quantified, independent) if on_left else BinaryOp(op, independent, quantified)
    )
    matrix = BinaryOp(op, body, independent) if on_left else BinaryOp(op, independent, body)
    expected = quantifier
    if on_left and op is Op.IMPLIES:
        expected = Quantifier.EXISTS if quantifier is Quantifier.FORALL else Quantifier.FORALL
    equivalent(original, Quantified(expected, "k", Type.INT, matrix))


def test_negated_nested_quantifiers() -> None:
    body = BinaryOp(Op.LT, Var("k"), Var("j"))
    inner = Quantified(Quantifier.EXISTS, "j", Type.INT, body)
    outer = Quantified(Quantifier.FORALL, "k", Type.INT, inner)
    negated = Quantified(Quantifier.FORALL, "j", Type.INT, negate(body))
    equivalent(negate(outer), Quantified(Quantifier.EXISTS, "k", Type.INT, negated))


def test_quantifier_does_not_capture_sibling_or_cross_equivalence() -> None:
    bound = Quantified(Quantifier.EXISTS, "k", Type.INT, BinaryOp(Op.LT, a, Var("k")))
    sibling = BinaryOp(Op.LT, Var("k"), b)
    for op in (Op.AND, Op.OR, Op.IMPLIES):
        for sides in ((bound, sibling), (sibling, bound)):
            original = BinaryOp(op, *sides)
            equivalent(original, original)
    iff = BinaryOp(Op.IFF, bound, BinaryOp(Op.LT, a, b))
    equivalent(iff, iff)


def test_same_binder_in_both_operands() -> None:
    body = BinaryOp(Op.LT, a, Var("k"))
    left = Quantified(Quantifier.EXISTS, "k", Type.INT, body)
    right = Quantified(Quantifier.FORALL, "k", Type.INT, BinaryOp(Op.LT, Var("k"), b))
    expected = Quantified(Quantifier.FORALL, "k", Type.INT, implies(body, right))
    equivalent(implies(left, right), expected)
