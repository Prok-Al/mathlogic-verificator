from fractions import Fraction

import pytest
import z3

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
    Store,
    Type,
    Var,
)
from core.lang.models import (
    BinaryOperator as Op,
)
from core.solvers.models import Failed, Proved, Unknown
from core.solvers.z3 import service
from core.solvers.z3.service import Z3Solver
from core.solvers.z3.translator import Translator
from core.vc.models import VcKind, VerificationCondition


def condition(formula: Expr) -> VerificationCondition:
    return VerificationCondition("f/entry", "f", VcKind.ENTRY, formula, None, "Условие")


def test_valid_and_invalid_integer_conditions() -> None:
    x = Var("число")
    solver = Z3Solver(5_000, 16)
    increasing = BinaryOp(Op.GT, BinaryOp(Op.ADD, x, IntLit(1)), x)
    assert solver.check(condition(increasing), {"число": Type.INT}) == Proved()
    failed = solver.check(condition(BinaryOp(Op.GT, x, IntLit(0))), {"число": Type.INT})
    assert isinstance(failed, Failed)
    assert failed.model.keys() == {"число"}
    assert int(failed.model["число"]) <= 0


def test_exact_rational_division_and_model() -> None:
    solver = Z3Solver(5_000, 16)
    a, b = Var("a"), Var("b")
    quotient = BinaryOp(Op.DIV, a, b)
    exact = BinaryOp(Op.EQ, BinaryOp(Op.MUL, quotient, b), a)
    nonzero = BinaryOp(Op.NE, b, IntLit(0))
    assert (
        solver.check(
            condition(BinaryOp(Op.IMPLIES, nonzero, exact)),
            {
                "a": Type.INT,
                "b": Type.INT,
            },
        )
        == Proved()
    )
    half = BinaryOp(Op.DIV, IntLit(1), IntLit(2))
    formula = BinaryOp(Op.NE, Var("r"), half)
    assert solver.check(condition(formula), {"r": Type.RAT, "флаг": Type.BOOL}) == Failed(
        {
            "r": Fraction(1, 2),
            "флаг": False,
        }
    )


@pytest.mark.parametrize(("operator", "result"), [(Op.INT_DIV, -1), (Op.MOD, 2)])
def test_euclidean_division_with_negative_divisor(operator: Op, result: int) -> None:
    value = BinaryOp(operator, IntLit(5), IntLit(-3))
    solver = Z3Solver(5_000, 16)
    assert solver.check(condition(BinaryOp(Op.EQ, value, IntLit(result))), {}) == Proved()


@pytest.mark.parametrize(("size", "expected"), [(-1, 0), (0, 0), (3, 3)])
def test_zeros_length(size: int, expected: int) -> None:
    zeros = Call(Builtin.ZEROS, (IntLit(size),))
    length = Call(Builtin.LEN, (zeros,))
    solver = Z3Solver(5_000, 16)
    assert solver.check(condition(BinaryOp(Op.EQ, length, IntLit(expected))), {}) == Proved()
    if size < 0:
        assert solver.check(condition(BinaryOp(Op.EQ, length, IntLit(size))), {}) == Failed({})


def test_symbolic_zeros_length() -> None:
    n = Var("n")
    zero = IntLit(0)
    length = Call(Builtin.LEN, (Call(Builtin.ZEROS, (n,)),))
    solver = Z3Solver(5_000, 16)
    for guard, expected in [(Op.GT, n), (Op.LE, zero)]:
        formula = BinaryOp(Op.IMPLIES, BinaryOp(guard, n, zero), BinaryOp(Op.EQ, length, expected))
        assert solver.check(condition(formula), {"n": Type.INT}) == Proved()


def test_polynomial_store_updates_the_selected_coefficient() -> None:
    p, i, v = Var("p"), Var("i"), Var("v")
    value = Index(Store(p, i, v), i)
    env = {"p": Type.POLY, "i": Type.INT, "v": Type.INT}
    assert Z3Solver(5_000, 16).check(condition(BinaryOp(Op.EQ, value, v)), env) == Proved()


def test_polynomial_counterexample_preserves_coefficients_beyond_display_limit() -> None:
    p = Var("p")
    length = Call(Builtin.LEN, (p,))
    size = BinaryOp(Op.EQ, length, IntLit(17))
    tail = BinaryOp(Op.NE, Index(p, IntLit(16)), IntLit(7))
    vc = condition(BinaryOp(Op.IMPLIES, size, tail))
    failed = Z3Solver(5_000, 16).check(vc, {"p": Type.POLY})
    assert isinstance(failed, Failed)
    coefficients = failed.model["p"]
    assert isinstance(coefficients, list)
    assert len(coefficients) == 17
    assert coefficients[16] == 7


def test_quantifiers_and_smtlib_export() -> None:
    solver = Z3Solver(5_000, 16)
    k = Var("k")
    square = BinaryOp(Op.MUL, k, k)
    formula = Quantified(Quantifier.FORALL, "k", Type.INT, BinaryOp(Op.GE, square, IntLit(0)))
    vc = condition(formula)
    assert solver.check(vc, {"k": Type.RAT}) == Proved()
    exported = z3.Solver()
    exported.from_string(solver.to_smtlib(vc, {"k": Type.RAT}))
    assert exported.check() == z3.unsat


def test_shared_terms_are_translated_once_for_verdict_and_export(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0
    combine = Translator._combine

    def counted(self, node, scope, terms):
        nonlocal calls
        calls += 1
        return combine(self, node, scope, terms)

    monkeypatch.setattr(Translator, "_combine", counted)
    term: Expr = Var("a")
    for _ in range(12):
        term = BinaryOp(Op.EQ, term, term)
    verdict, smtlib = Z3Solver(5000, 16).check_with_smtlib(condition(term), {"a": Type.BOOL})
    assert calls == 13
    assert verdict == Proved()
    exported = z3.Solver()
    exported.from_string(smtlib)
    assert exported.check() == z3.unsat


def test_shared_body_keeps_separate_quantifier_bindings() -> None:
    body = BinaryOp(Op.EQ, Var("k"), IntLit(0))
    universal = Quantified(Quantifier.FORALL, "k", Type.INT, body)
    existential = Quantified(Quantifier.EXISTS, "k", Type.INT, body)
    vc = condition(BinaryOp(Op.NE, universal, existential))
    assert Z3Solver(5000, 16).check(vc, {}) == Proved()


def test_unknown_preserves_solver_reason(monkeypatch: pytest.MonkeyPatch) -> None:
    class TimedOutSolver(z3.Solver):
        def check(self, *assumptions):
            return z3.unknown

        def reason_unknown(self) -> str:
            return "timeout"

    monkeypatch.setattr(z3, "Solver", TimedOutSolver)
    assert Z3Solver(1, 16).check(condition(BoolLit(True)), {}) == Unknown("timeout")


def test_model_can_report_very_large_integers() -> None:
    integer = 10**5_000
    formula = BinaryOp(Op.NE, Var("x"), IntLit(integer))
    assert Z3Solver(5_000, 16).check(condition(formula), {"x": Type.INT}) == Failed({"x": integer})


def test_irrational_model_is_not_reported_as_a_rational_counterexample() -> None:
    x = Var("x")
    formula = BinaryOp(Op.NE, BinaryOp(Op.MUL, x, x), IntLit(2))
    assert isinstance(Z3Solver(5_000, 16).check(condition(formula), {"x": Type.RAT}), Unknown)


def test_polynomial_variables_have_nonnegative_length() -> None:
    formula = BinaryOp(Op.GE, Call(Builtin.LEN, (Var("p"),)), IntLit(0))
    assert Z3Solver(5_000, 16).check(condition(formula), {"p": Type.POLY}) == Proved()


def scripted_unknown(monkeypatch: pytest.MonkeyPatch, reason: str) -> None:
    class UnknownSolver(z3.Solver):
        def check(self, *assumptions):
            return z3.unknown

        def reason_unknown(self) -> str:
            return reason

    monkeypatch.setattr(z3, "Solver", UnknownSolver)


@pytest.mark.parametrize("reason", ["timeout", "canceled"])
def test_expired_time_limit_has_canonical_reason(
    monkeypatch: pytest.MonkeyPatch, reason: str
) -> None:
    scripted_unknown(monkeypatch, reason)
    assert Z3Solver(5_000, 16).check(condition(BoolLit(True)), {}) == Unknown("timeout")


def test_any_unknown_after_deadline_is_timeout(monkeypatch: pytest.MonkeyPatch) -> None:
    clock = iter([0.0, 0.0, 6.0])
    monkeypatch.setattr(service, "monotonic", lambda: next(clock))
    scripted_unknown(monkeypatch, "interrupted from keyboard")
    assert Z3Solver(5_000, 16).check(condition(BoolLit(True)), {}) == Unknown("timeout")


def test_cancellation_without_time_limit_keeps_solver_reason(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scripted_unknown(monkeypatch, "canceled")
    assert Z3Solver(0, 16).check(condition(BoolLit(True)), {}) == Unknown("canceled")


def test_other_unknown_reason_is_preserved_before_deadline(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    scripted_unknown(monkeypatch, "incomplete quantifiers")
    verdict = Z3Solver(5_000, 16).check(condition(BoolLit(True)), {})
    assert verdict == Unknown("incomplete quantifiers")


def test_real_gcd_does_not_expose_timeout_cancellation() -> None:
    a, b = Var("a"), Var("b")
    left = Call(Builtin.GCD, (a, b))
    right = Call(Builtin.GCD, (BinaryOp(Op.ADD, a, b), b))
    vc = condition(BinaryOp(Op.EQ, left, right))
    verdict = Z3Solver(200, 16).check(vc, {"a": Type.INT, "b": Type.INT})
    assert verdict in (Proved(), Unknown("timeout"))
