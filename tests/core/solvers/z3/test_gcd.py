from math import gcd

import pytest
import z3

from core.lang.builders import conjoin, implies
from core.lang.models import (
    BinaryOp,
    BoolLit,
    Builtin,
    Call,
    Expr,
    IntLit,
    Quantified,
    Quantifier,
    Type,
    Var,
)
from core.lang.models import BinaryOperator as Op
from core.solvers.models import Failed, Proved
from core.solvers.z3.service import Z3Solver
from core.solvers.z3.translator import Translator
from core.vc.models import VcKind, VerificationCondition

A, B, X, Y = (Var(name) for name in ("a", "b", "x", "y"))
ZERO = IntLit(0)
ENV = {var.name: Type.INT for var in (A, B, X, Y)}


def condition(formula: Expr, kind: VcKind = VcKind.ENTRY) -> VerificationCondition:
    return VerificationCondition("gcd/vc", "gcd", kind, formula, None, "НОД")


def gcd_call(left: Expr, right: Expr) -> Call:
    return Call(Builtin.GCD, (left, right))


def nonnegative(left: Expr, right: Expr) -> Expr:
    return conjoin([BinaryOp(Op.GE, left, ZERO), BinaryOp(Op.GE, right, ZERO)])


def domain(left: Expr, right: Expr) -> Expr:
    nonzero = BinaryOp(Op.OR, BinaryOp(Op.GT, left, ZERO), BinaryOp(Op.GT, right, ZERO))
    return conjoin([nonnegative(left, right), nonzero])


def invariant(left: Expr, right: Expr) -> Expr:
    equality = BinaryOp(Op.EQ, gcd_call(left, right), gcd_call(A, B))
    return conjoin([domain(left, right), equality])


@pytest.mark.parametrize(
    "vc",
    [
        condition(implies(domain(A, B), invariant(A, B))),
        condition(
            implies(
                conjoin([invariant(X, Y), BinaryOp(Op.NE, Y, ZERO)]),
                invariant(Y, BinaryOp(Op.MOD, X, Y)),
            ),
            VcKind.LOOP_PRESERVE,
        ),
        condition(
            implies(
                conjoin([invariant(X, Y), BinaryOp(Op.EQ, Y, ZERO)]),
                conjoin([BinaryOp(Op.GT, X, ZERO), BinaryOp(Op.EQ, X, gcd_call(A, B))]),
            ),
            VcKind.LOOP_EXIT,
        ),
    ],
)
def test_euclid_verification_conditions(vc: VerificationCondition) -> None:
    assert Z3Solver(5_000, 16).check(vc, ENV) == Proved()


def test_broken_precondition_gives_zero_inputs() -> None:
    vc = condition(implies(nonnegative(A, B), invariant(A, B)))
    failed = Z3Solver(5_000, 16).check(vc, ENV)
    assert isinstance(failed, Failed)
    assert failed.model["a"] == failed.model["b"] == 0


def test_weak_invariant_gives_a_real_counterexample() -> None:
    weak_exit = condition(
        implies(
            conjoin([domain(X, Y), BinaryOp(Op.EQ, Y, ZERO)]),
            BinaryOp(Op.EQ, X, gcd_call(A, B)),
        ),
        VcKind.LOOP_EXIT,
    )
    failed = Z3Solver(5_000, 16).check(weak_exit, ENV)
    assert isinstance(failed, Failed)
    a, b, x, y = (failed.model[name] for name in ("a", "b", "x", "y"))
    assert isinstance(a, int)
    assert isinstance(b, int)
    assert isinstance(x, int)
    assert x > 0
    assert y == 0
    assert gcd(a, b) != x


def test_ground_refinement_eliminates_spurious_models() -> None:
    term = gcd_call(gcd_call(IntLit(-6), IntLit(4)), IntLit(3))
    vc = condition(BinaryOp(Op.EQ, term, IntLit(1)))
    assert Z3Solver(5_000, 16).check(vc, {}) == Proved()


def test_quantified_gcd_and_its_smtlib() -> None:
    k = Var("k")
    body = BinaryOp(Op.EQ, gcd_call(k, ZERO), Call(Builtin.ABS, (k,)))
    vc = condition(Quantified(Quantifier.FORALL, "k", Type.INT, body))
    solver = Z3Solver(5_000, 16)
    assert solver.check(vc, {}) == Proved()
    smt = z3.Solver()
    smt.set(timeout=5_000)
    smt.from_string(solver.to_smtlib(vc, {}))
    assert smt.check() == z3.unsat


def test_gcd_under_unrelated_quantifier_finds_counterexample() -> None:
    k = Var("k")
    coprime = BinaryOp(Op.EQ, gcd_call(A, IntLit(2)), IntLit(1))
    square = BinaryOp(Op.GE, BinaryOp(Op.MUL, k, k), ZERO)
    body = implies(BinaryOp(Op.GT, A, ZERO), conjoin([coprime, square]))
    vc = condition(Quantified(Quantifier.FORALL, "k", Type.INT, body))

    failed = Z3Solver(5_000, 16).check(vc, {"a": Type.INT})
    assert isinstance(failed, Failed)
    a = failed.model["a"]
    assert isinstance(a, int)
    assert a > 0
    assert gcd(a, 2) != 1


def test_gcd_detects_outer_variable_inside_second_argument() -> None:
    offset = BinaryOp(Op.ADD, Var("k"), IntLit(1))
    body = BinaryOp(Op.EQ, gcd_call(A, offset), Var("j"))
    inner = Quantified(Quantifier.EXISTS, "j", Type.INT, body)
    translator = Translator(z3.Context(), {"a": Type.INT})
    translator.formula(Quantified(Quantifier.FORALL, "k", Type.INT, inner))

    assert translator.has_quantified_gcd
    assert not translator.ground_gcd_calls


def test_non_gcd_export_omits_gcd_axioms() -> None:
    smtlib = Z3Solver(5_000, 16).to_smtlib(condition(BoolLit(True)), {})
    assert "gcd" not in smtlib


def test_gcd_with_one() -> None:
    vc = condition(BinaryOp(Op.EQ, gcd_call(A, IntLit(1)), IntLit(1)))
    assert Z3Solver(5_000, 16).check(vc, {"a": Type.INT}) == Proved()


def test_reduced_fraction_is_coprime() -> None:
    numerator = Call(Builtin.ABS, (A,))
    divisor = gcd_call(numerator, B)
    reduced = gcd_call(BinaryOp(Op.INT_DIV, numerator, divisor), BinaryOp(Op.INT_DIV, B, divisor))
    vc = condition(implies(BinaryOp(Op.GT, B, ZERO), BinaryOp(Op.EQ, reduced, IntLit(1))))
    assert Z3Solver(5_000, 16).check(vc, {"a": Type.INT, "b": Type.INT}) == Proved()


def test_gcd_counterexample_outside_small_search_range() -> None:
    fixed = BinaryOp(Op.EQ, A, IntLit(12))
    coprime = BinaryOp(Op.EQ, gcd_call(A, IntLit(18)), IntLit(1))
    vc = condition(implies(fixed, coprime))
    assert Z3Solver(5_000, 16).check(vc, {"a": Type.INT}) == Failed({"a": 12})
