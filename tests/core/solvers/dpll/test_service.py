from core.lang.builders import FALSE, TRUE, implies, negate
from core.lang.models import (
    BinaryOp,
    Expr,
    Index,
    IntLit,
    Quantified,
    Quantifier,
    Span,
    Type,
    Var,
)
from core.lang.models import BinaryOperator as Op
from core.solvers.dpll.abstraction import abstract
from core.solvers.dpll.service import DpllSolver
from core.solvers.models import Failed, Proved, Unknown, Verdict
from core.vc.models import VcKind, VerificationCondition

ENV = {"a": Type.BOOL, "b": Type.BOOL, "x": Type.INT, "p": Type.POLY}
A, B, X = Var("a"), Var("b"), Var("x")


def _check(expr: Expr) -> Verdict:
    vc = VerificationCondition("f/entry", "f", VcKind.ENTRY, expr, None, "")
    return DpllSolver().check(vc, ENV)


def test_self_implication_is_proved() -> None:
    assert _check(implies(A, A)) == Proved()


def test_implication_returns_only_the_program_counterexample() -> None:
    assert _check(implies(A, B)) == Failed({"a": True, "b": False})


def test_boolean_equality_and_inequality_of_compound_expressions() -> None:
    equality = BinaryOp(Op.EQ, implies(A, B), BinaryOp(Op.OR, negate(A), B))
    inequality = BinaryOp(Op.NE, equality, negate(TRUE))
    assert _check(inequality) == Proved()
    assert _check(BinaryOp(Op.NE, A, TRUE)) == Failed({"a": True, "b": False})


def test_counterexample_fills_unused_booleans_only() -> None:
    assert _check(FALSE) == Failed({"a": False, "b": False})


def test_equal_comparisons_share_atoms_despite_different_positions() -> None:
    first = BinaryOp(Op.GT, X, IntLit(0), span=Span(1, 1, 1, 6))
    second = BinaryOp(Op.GT, X, IntLit(0), span=Span(2, 1, 2, 6))
    formula = BinaryOp(Op.OR, first, negate(second))
    assert not abstract(formula, ENV).exact
    assert _check(formula) == Proved()


def test_non_boolean_counterexamples_are_not_reported_as_real() -> None:
    assert _check(BinaryOp(Op.GT, X, IntLit(0))) == Unknown(
        "Формула содержит арифметику; булева абстракция выполнима"
    )
    assert isinstance(_check(BinaryOp(Op.EQ, X, IntLit(1))), Unknown)
    assert isinstance(_check(BinaryOp(Op.GT, Index(Var("p"), X), IntLit(0))), Unknown)
    positive = BinaryOp(Op.GT, Var("k"), IntLit(0))
    assert isinstance(_check(Quantified(Quantifier.FORALL, "k", Type.INT, positive)), Unknown)


def test_numeric_atoms_and_boolean_variables_never_alias() -> None:
    positive = BinaryOp(Op.GT, X, IntLit(0))
    negative = BinaryOp(Op.LT, X, IntLit(0))
    assert isinstance(_check(implies(positive, A)), Unknown)
    assert isinstance(_check(implies(positive, negative)), Unknown)


def test_deep_arithmetic_atoms_are_compared_structurally() -> None:
    def comparison(start: int) -> Expr:
        term: Expr = IntLit(start)
        for _ in range(1200):
            term = BinaryOp(Op.ADD, term, X)
        return BinaryOp(Op.GE, term, IntLit(0))

    assert isinstance(_check(comparison(0)), Unknown)
    assert _check(implies(comparison(0), comparison(0))) == Proved()
    assert isinstance(_check(implies(comparison(0), comparison(1))), Unknown)
