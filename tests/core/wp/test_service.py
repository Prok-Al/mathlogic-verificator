import pytest

from core.lang.builders import TRUE, conjoin, implies, negate
from core.lang.models import (
    Assert,
    Assign,
    Assume,
    BinaryOp,
    Command,
    Expr,
    If,
    Index,
    IndexAssign,
    IntLit,
    Seq,
    Skip,
    Span,
    Store,
    Var,
    While,
)
from core.lang.models import BinaryOperator as Op
from core.vc.models import VcKind
from core.wp.service import WpCalculator, WpResult

x, y, p, b = Var("x"), Var("y"), Var("p"), Var("b")
zero, one = IntLit(0), IntLit(1)
post = BinaryOp(Op.GT, x, zero)
yes = BinaryOp(Op.GT, one, zero)
no = BinaryOp(Op.GT, zero, zero)


@pytest.mark.parametrize(
    ("cmd", "expected"),
    [
        (Skip(), post),
        (Assign("x", one), yes),
        (Seq(()), post),
        (Seq((Assign("y", one), Assign("x", y))), yes),
        (Assert(b), conjoin([b, post])),
        (Assume(b), implies(b, post)),
        (
            If(b, Assign("x", one), Assign("x", zero)),
            conjoin([implies(b, yes), implies(negate(b), no)]),
        ),
        (If(b, Assign("x", one), Skip()), conjoin([implies(b, yes), implies(negate(b), post)])),
    ],
)
def test_wp(cmd: Command, expected: Expr) -> None:
    assert WpCalculator().wp(cmd, post, "f") == WpResult(expected)


def test_index_assignment_produces_functional_update() -> None:
    result = WpCalculator().wp(IndexAssign("p", x, y), Index(p, x), "f")
    assert result.formula == Index(Store(p, x, y), x)


def test_loop_uses_all_invariants_and_preserves_location() -> None:
    span = Span(7, 3, 10, 4)
    loop = While(b, (post, Var("ok")), None, Assign("x", one), span=span)
    result = WpCalculator().wp(loop, post, "f")
    inv = conjoin([post, Var("ok")])
    keep, leave = result.conditions
    assert result.formula == inv
    assert keep.kind is VcKind.LOOP_PRESERVE
    assert leave.kind is VcKind.LOOP_EXIT
    assert keep.span == leave.span == span
    assert keep.formula == implies(conjoin([inv, b]), conjoin([yes, Var("ok")]))
    assert leave.formula == implies(conjoin([inv, negate(b)]), post)


def test_no_invariants_means_true() -> None:
    result = WpCalculator().wp(While(b, (), None, Skip()), post, "f")
    assert result.formula == TRUE
    assert len(result.conditions) == 2


def test_nested_loops_in_both_branches() -> None:
    inner = While(b, (post,), None, Skip(), span=Span(4, 1, 4, 6))
    outer = While(b, (b,), None, inner, span=Span(3, 1, 5, 1))
    other = While(b, (), None, Skip(), span=Span(8, 1, 8, 6))
    result = WpCalculator().wp(If(b, outer, other), post, "f")
    assert [c.id for c in result.conditions] == [
        f"f/loop@{line}/{kind}" for line in (3, 4, 8) for kind in ("preserve", "exit")
    ]
    assert result.conditions[0].formula == implies(conjoin([b, b]), post)
    assert result.conditions[3].formula == implies(conjoin([post, negate(b)]), b)
