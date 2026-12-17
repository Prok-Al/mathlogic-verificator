from fractions import Fraction

import pytest

from core.interpreter.exceptions import RuntimeFault
from core.interpreter.models import ViolationKind
from core.interpreter.service import Interpreter
from core.lang.builders import TRUE
from core.lang.models import (
    Assert,
    Assign,
    Assume,
    BinaryOp,
    BoolLit,
    Command,
    Expr,
    Function,
    If,
    IndexAssign,
    IntLit,
    Quantified,
    Quantifier,
    Seq,
    Skip,
    Span,
    Type,
    Var,
    VarDecl,
    While,
)
from core.lang.models import BinaryOperator as Op

LINE = Span(3, 5, 3, 10)
FALSE = BoolLit(False, span=LINE)
ZERO = IntLit(0)
ONE = IntLit(1)
R = Var("r")
RESULT = VarDecl("r", Type.INT)


def function(
    body: Command,
    *,
    params: tuple[VarDecl, ...] = (),
    returns: tuple[VarDecl, ...] = (),
    requires: tuple[Expr, ...] = (),
    ensures: tuple[Expr, ...] = (),
) -> Function:
    return Function("f", params, returns, (), requires, ensures, body)


def test_control_flow_and_step_count() -> None:
    loop = While(
        BinaryOp(Op.LT, R, IntLit(3)),
        (BinaryOp(Op.GE, R, ZERO),),
        None,
        Assign("r", BinaryOp(Op.ADD, R, ONE)),
    )
    body = Seq((If(Var("a"), Assign("r", ZERO), Assign("r", ONE)), loop))
    f = function(body, params=(VarDecl("a", Type.BOOL),), returns=(RESULT,))
    interpreter = Interpreter(9, 1)
    first = interpreter.run(f, {"a": True})
    second = interpreter.run(f, {"a": False})
    assert first.outputs == second.outputs == {"r": 3}
    assert first.steps == 9
    assert second.steps == 7
    assert first.final_state == {"a": True, "r": 3}


def test_rat_widening_and_polynomial_copies() -> None:
    body = Seq((Assign("d", Var("p")), IndexAssign("d", ZERO, ONE), Assign("r", ONE)))
    f = function(
        body,
        params=(VarDecl("p", Type.POLY), VarDecl("a", Type.RAT)),
        returns=(VarDecl("d", Type.POLY), VarDecl("r", Type.RAT)),
    )
    source = [4, 5]
    result = Interpreter(3, 1).run(f, {"p": source, "a": 2})
    assert source == [4, 5]
    assert result.final_state["p"] == [4, 5]
    assert result.outputs["d"] == [1, 5]
    assert isinstance(result.outputs["r"], Fraction)
    assert isinstance(result.final_state["a"], Fraction)


@pytest.mark.parametrize(
    ("f", "kind", "steps"),
    [
        (function(Assert(FALSE), requires=(TRUE, FALSE)), ViolationKind.REQUIRES, 0),
        (function(Seq((Assert(FALSE), Skip())), ensures=(FALSE,)), ViolationKind.ASSERT, 1),
        (function(Skip(), ensures=(TRUE, FALSE)), ViolationKind.ENSURES, 1),
        (function(While(FALSE, (TRUE, FALSE), None, Skip())), ViolationKind.INVARIANT_ENTRY, 1),
    ],
)
def test_first_violation_stops_execution(f: Function, kind: ViolationKind, steps: int) -> None:
    result = Interpreter(10, 1).run(f, {})
    assert result.violation is not None
    assert result.violation.kind is kind
    assert result.violation.span == LINE
    assert result.steps == steps


def test_invariant_checked_after_last_iteration_even_when_guard_becomes_false() -> None:
    test = BinaryOp(Op.EQ, R, ZERO, span=LINE)
    loop = While(test, (test,), None, Assign("r", ONE))
    f = function(Seq((Assign("r", ZERO), loop)), returns=(RESULT,))
    result = Interpreter(3, 1).run(f, {})
    assert result.violation is not None
    assert result.violation.kind is ViolationKind.INVARIANT_PRESERVE
    assert result.violation.span == LINE
    assert result.outputs == {"r": 1}
    assert result.steps == 3


def test_false_assumption_skips_rest_and_postcondition() -> None:
    body = Seq((Assume(TRUE), Assume(FALSE), Assert(FALSE)))
    result = Interpreter(10, 1).run(function(body, ensures=(FALSE,)), {})
    assert result.violation is None
    assert result.steps == 2
    assert result.stop_reason is not None
    assert "Допущение не выполнено" in result.stop_reason


def test_report_tracks_only_evaluated_quantifiers_in_the_current_run() -> None:
    check = Quantified(Quantifier.FORALL, "k", Type.INT, TRUE)
    body = Seq((Assign("r", IntLit(-7)), Assert(check), Assign("r", ONE)))
    interpreter = Interpreter(10, 2)
    result = interpreter.run(function(body, returns=(RESULT,), ensures=(check,)), {})
    assert result.max_quantifier_radius == 7
    skipped = interpreter.run(function(Assert(BinaryOp(Op.OR, TRUE, check))), {})
    assert skipped.max_quantifier_radius is None


@pytest.mark.parametrize("index", [-1, 2])
def test_invalid_write(index: int) -> None:
    body = Seq((Assign("d", Var("p")), IndexAssign("d", IntLit(index), ONE, span=LINE)))
    f = function(body, params=(VarDecl("p", Type.POLY),), returns=(VarDecl("d", Type.POLY),))
    with pytest.raises(RuntimeFault, match="за границы") as error:
        Interpreter(10, 1).run(f, {"p": [4, 5]})
    assert error.value.diagnostics[0].span == LINE


def test_uninitialized_variable_read() -> None:
    f = function(Assign("r", Var("r", span=LINE)), returns=(RESULT,))
    with pytest.raises(RuntimeFault, match="не инициализирована") as error:
        Interpreter(5, 1).run(f, {})
    assert error.value.diagnostics[0].span == LINE


@pytest.mark.parametrize("body", [Skip(span=LINE), Seq(())])
def test_infinite_loop_stops_at_step_limit(body: Command) -> None:
    loop = While(TRUE, (), None, body, span=LINE)
    with pytest.raises(RuntimeFault, match="лимит шагов") as error:
        Interpreter(5, 1).run(function(loop), {})
    assert error.value.diagnostics[0].span == LINE
