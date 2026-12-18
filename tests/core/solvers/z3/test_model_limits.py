from decimal import Decimal

import pytest
import z3

from core.interpreter.models import ViolationKind
from core.interpreter.service import Interpreter
from core.lang.builders import conjoin
from core.lang.models import (
    Assign,
    BinaryOp,
    BoolLit,
    Builtin,
    Call,
    Expr,
    Function,
    Index,
    IntLit,
    Type,
    Var,
    VarDecl,
)
from core.lang.models import BinaryOperator as Op
from core.solvers.models import Failed, Proved, Unknown
from core.solvers.z3 import service
from core.solvers.z3.service import Z3Solver
from core.solvers.z3.translator import PolyTerm
from core.vc.models import VcKind, VerificationCondition


def condition(formula: Expr) -> VerificationCondition:
    return VerificationCondition("f/entry", "f", VcKind.ENTRY, formula, None, "Условие")


def length(name: str = "p") -> Call:
    return Call(Builtin.LEN, (Var(name),))


@pytest.mark.parametrize("timeout_ms", [0, 5_000])
@pytest.mark.parametrize("threshold", [1_000, 300_000])
def test_long_counterexample_is_exact_and_replayable_without_pointwise_extraction(
    monkeypatch: pytest.MonkeyPatch, timeout_ms: int, threshold: int
) -> None:
    selections = 0
    evaluations = 0
    original = z3.ModelRef.eval

    def counted(self, term, *args, **kwargs):
        nonlocal selections, evaluations
        evaluations += 1
        selections += int(z3.is_select(term))
        return original(self, term, *args, **kwargs)

    monkeypatch.setattr(z3.ModelRef, "eval", counted)
    precondition = conjoin(
        [
            BinaryOp(Op.GT, length(), IntLit(threshold)),
            BinaryOp(Op.EQ, Index(Var("p"), IntLit(0)), IntLit(2)),
            BinaryOp(Op.EQ, Index(Var("p"), IntLit(threshold)), IntLit(7)),
        ]
    )
    vc = condition(BinaryOp(Op.IMPLIES, precondition, BoolLit(False)))
    failed = Z3Solver(timeout_ms, 16).check(vc, {"p": Type.POLY})

    assert isinstance(failed, Failed)
    polynomial = failed.model["p"]
    assert type(polynomial) is list
    assert len(polynomial) > threshold
    assert polynomial[0] == 2
    assert polynomial[threshold] == 7
    assert selections == 0
    assert evaluations == 2

    function = Function(
        "f",
        (VarDecl("p", Type.POLY),),
        (VarDecl("r", Type.INT),),
        (),
        (precondition,),
        (BinaryOp(Op.EQ, Var("r"), IntLit(0)),),
        Assign("r", IntLit(1)),
    )
    replay = Interpreter(100, 32).run(function, {"p": polynomial})
    assert replay.violation is not None
    assert replay.violation.kind is ViolationKind.ENSURES
    assert replay.outputs == {"r": 1}


@pytest.mark.parametrize("display_limit", [0, 3, 16])
def test_short_polynomials_are_only_retractable_hints(
    monkeypatch: pytest.MonkeyPatch, display_limit: int
) -> None:
    checks = []
    original = z3.Solver.check

    def recorded(self, *assumptions):
        checks.append(assumptions)
        return original(self, *assumptions)

    monkeypatch.setattr(z3.Solver, "check", recorded)
    vc = condition(BinaryOp(Op.LE, length(), IntLit(display_limit)))
    verdict, smtlib = Z3Solver(5_000, display_limit).check_with_smtlib(vc, {"p": Type.POLY})

    assert isinstance(verdict, Failed)
    polynomial = verdict.model["p"]
    assert isinstance(polynomial, list)
    assert len(polynomial) > display_limit
    assert len(checks) == 2
    assert len(checks[0]) == 1
    assert checks[0][0].arg(1).as_long() == display_limit
    assert not checks[1]

    exported = z3.Solver()
    exported.from_string(smtlib)
    assert exported.check() == z3.sat


def test_satisfiable_short_hint_is_used(monkeypatch: pytest.MonkeyPatch) -> None:
    checks = []
    original = z3.Solver.check

    def recorded(self, *assumptions):
        checks.append(assumptions)
        return original(self, *assumptions)

    monkeypatch.setattr(z3.Solver, "check", recorded)
    failed = Z3Solver(5_000, 3).check(condition(BoolLit(False)), {"p": Type.POLY})
    assert isinstance(failed, Failed)
    assert failed.model == {"p": []}
    assert len(checks) == 1
    assert checks[0][0].arg(1).as_long() == 3


def test_unknown_under_short_hint_is_retried_unrestricted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checks = []
    original = z3.Solver.check

    def recorded(self, *assumptions):
        checks.append(assumptions)
        return z3.unknown if assumptions else original(self)

    monkeypatch.setattr(z3.Solver, "check", recorded)
    failed = Z3Solver(5_000, 16).check(condition(BoolLit(False)), {"p": Type.POLY})
    assert isinstance(failed, Failed)
    assert len(checks) == 2
    assert checks[0]
    assert not checks[1]


def test_valid_condition_is_proved_only_after_unrestricted_check(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    checks = []
    original = z3.Solver.check

    def recorded(self, *assumptions):
        checks.append(assumptions)
        return original(self, *assumptions)

    monkeypatch.setattr(z3.Solver, "check", recorded)
    vc = condition(BinaryOp(Op.GE, length(), IntLit(0)))
    assert Z3Solver(5_000, 16).check(vc, {"p": Type.POLY}) == Proved()
    assert len(checks) == 2
    assert checks[0]
    assert not checks[1]


def test_refinement_keeps_polynomial_hints(monkeypatch: pytest.MonkeyPatch) -> None:
    checks = []
    original = z3.Solver.check

    def recorded(self, *assumptions):
        checks.append(assumptions)
        return original(self, *assumptions)

    def facts(model, function, calls):
        return [z3.BoolVal(True, ctx=model.ctx)] if len(checks) == 1 else []

    monkeypatch.setattr(z3.Solver, "check", recorded)
    monkeypatch.setattr(service, "missing_gcd_facts", facts)
    failed = Z3Solver(5_000, 16).check(condition(BoolLit(False)), {"p": Type.POLY, "x": Type.INT})
    assert isinstance(failed, Failed)
    assert len(checks) == 2
    assert len(checks[0]) == 1
    assert len(checks[1]) == 2
    assert checks[0][0].eq(checks[1][0])


@pytest.mark.parametrize("timeout_ms", [0, 5_000])
def test_oversized_model_is_rejected_before_array_extraction(
    monkeypatch: pytest.MonkeyPatch, timeout_ms: int
) -> None:
    evaluated_arrays = 0
    original = z3.ModelRef.eval

    def counted(self, term, *args, **kwargs):
        nonlocal evaluated_arrays
        evaluated_arrays += int(z3.is_array(term))
        return original(self, term, *args, **kwargs)

    monkeypatch.setattr(z3.ModelRef, "eval", counted)
    vc = condition(BinaryOp(Op.LE, length(), IntLit(100_000_000)))
    verdict = Z3Solver(timeout_ms, 16).check(vc, {"p": Type.POLY})
    assert isinstance(verdict, Unknown)
    assert "100000001" in verdict.reason
    assert "лимит полного извлечения" in verdict.reason
    assert evaluated_arrays == 0


def test_huge_length_diagnostic_does_not_hit_python_integer_string_limit() -> None:
    huge = 10**5_000
    integers = z3.IntSort()
    term = PolyTerm(z3.K(integers, 0), z3.IntVal(Decimal(huge)))
    verdict = Z3Solver._value(z3.Model(), term, None)
    assert isinstance(verdict, Unknown)
    assert str(Decimal(huge)) in verdict.reason


def test_coefficient_budget_is_shared_by_all_polynomials(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service, "MAX_MODEL_COEFFICIENTS", 40)
    precondition = conjoin([BinaryOp(Op.EQ, length(name), IntLit(21)) for name in ("p", "q")])
    vc = condition(BinaryOp(Op.IMPLIES, precondition, BoolLit(False)))
    verdict = Z3Solver(0, 16).check(vc, {"p": Type.POLY, "q": Type.POLY})
    assert isinstance(verdict, Unknown)
    assert "оставшийся лимит полного извлечения коэффициентов — 19" in verdict.reason


def test_store_order_nonzero_default_and_out_of_range_updates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    array = z3.K(z3.IntSort(), 5)
    for index, value in [(1, 7), (-1, 8), (10, 9), (1, 11), (3, -2)]:
        array = z3.Store(array, index, value)
    original = z3.ModelRef.eval

    def uncollapsed(self, term, *args, **kwargs):
        return array if term.eq(array) else original(self, term, *args, **kwargs)

    monkeypatch.setattr(z3.ModelRef, "eval", uncollapsed)
    term = PolyTerm(array, z3.IntVal(4))
    assert Z3Solver._value(z3.Model(), term, None) == [5, 11, 5, -2]


def test_small_lambda_array_has_exact_pointwise_fallback() -> None:
    index = z3.Int("i")
    array = z3.Lambda(index, index * index)
    term = PolyTerm(array, z3.IntVal(4))
    assert Z3Solver._value(z3.Model(), term, None) == [0, 1, 4, 9]


def test_large_lambda_array_does_not_start_unbounded_pointwise_extraction(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    original = z3.ModelRef.eval

    def no_select(self, term, *args, **kwargs):
        assert not z3.is_select(term)
        return original(self, term, *args, **kwargs)

    monkeypatch.setattr(z3.ModelRef, "eval", no_select)
    index = z3.Int("i")
    array = z3.Lambda(index, index * index)
    term = PolyTerm(array, z3.IntVal(service.MAX_SELECT_COEFFICIENTS + 1))
    verdict = Z3Solver._value(z3.Model(), term, None)
    assert isinstance(verdict, Unknown)
    assert "лимит поэлементного извлечения" in verdict.reason


def test_store_traversal_is_bounded_even_without_timeout(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service, "MAX_ARRAY_STORES", 1)
    array = z3.Store(z3.Store(z3.K(z3.IntSort(), 0), 0, 4), 1, 7)
    term = PolyTerm(array, z3.IntVal(service.MAX_SELECT_COEFFICIENTS + 1))
    verdict = Z3Solver._value(z3.Model(), term, None)
    assert isinstance(verdict, Unknown)
    assert "лимит поэлементного извлечения" in verdict.reason


def test_small_array_still_extracts_after_store_traversal_limit(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(service, "MAX_ARRAY_STORES", 1)
    array = z3.Store(z3.Store(z3.K(z3.IntSort(), 0), 0, 4), 1, 7)
    term = PolyTerm(array, z3.IntVal(3))
    assert Z3Solver._value(z3.Model(), term, None) == [4, 7, 0]


@pytest.mark.parametrize("use_lambda", [False, True])
def test_deadline_is_checked_during_polynomial_extraction(
    monkeypatch: pytest.MonkeyPatch, use_lambda: bool
) -> None:
    monkeypatch.setattr(service, "monotonic", lambda: 2.0)
    index = z3.Int("i")
    array = z3.Lambda(index, index * index) if use_lambda else z3.K(z3.IntSort(), 7)
    term = PolyTerm(array, z3.IntVal(3))
    assert Z3Solver._value(z3.Model(), term, 1.0) == Unknown("timeout")


def test_hinted_check_uses_only_half_of_remaining_budget(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    timeouts = []
    checks = []
    original_set = z3.Solver.set

    def recorded_set(self, *args, **kwargs):
        timeouts.append(kwargs["timeout"])
        return original_set(self, *args, **kwargs)

    def recorded_check(self, *assumptions):
        checks.append(assumptions)
        return z3.unknown if assumptions else z3.unsat

    monkeypatch.setattr(service, "monotonic", lambda: 0.0)
    monkeypatch.setattr(z3.Solver, "set", recorded_set)
    monkeypatch.setattr(z3.Solver, "check", recorded_check)
    vc = condition(BinaryOp(Op.GE, length(), IntLit(0)))
    assert Z3Solver(1_000, 16).check(vc, {"p": Type.POLY}) == Proved()
    assert timeouts == [500, 1_000]
    assert checks[0]
    assert not checks[1]
