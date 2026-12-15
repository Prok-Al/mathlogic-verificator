from dataclasses import replace

from core.lang.builders import FALSE, TRUE, conjoin, implies, negate
from core.lang.models import (
    Assert,
    Assign,
    Assume,
    BinaryOp,
    Builtin,
    Call,
    Function,
    If,
    Index,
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
from core.lang.printer import to_text
from core.vc.models import VcKind
from core.vc.service import VcGenerator
from core.wp.service import WpCalculator
from core.wp.substitution import free_vars, postorder

generator = VcGenerator(WpCalculator())
zero, one = IntLit(0), IntLit(1)


def test_gcd_obligations_match_manual_derivation() -> None:
    a, b, x, y, t, r = map(Var, ("a", "b", "x", "y", "t", "r"))

    def domain(u: Var, v: Var) -> BinaryOp:
        nonnegative = BinaryOp(Op.AND, BinaryOp(Op.GE, u, zero), BinaryOp(Op.GE, v, zero))
        positive = BinaryOp(Op.OR, BinaryOp(Op.GT, u, zero), BinaryOp(Op.GT, v, zero))
        return BinaryOp(Op.AND, nonnegative, positive)

    initial = Call(Builtin.GCD, (a, b))
    invariant = BinaryOp(Op.EQ, Call(Builtin.GCD, (x, y)), initial)
    step = Seq((Assign("t", y), Assign("y", BinaryOp(Op.MOD, x, y)), Assign("x", t)))
    loop = While(
        BinaryOp(Op.NE, y, zero), (domain(x, y), invariant), None, step, span=Span(7, 3, 12, 4)
    )
    body = Seq((Assign("x", a), Assign("y", b), loop, Assign("r", x)))
    params = (VarDecl("a", Type.INT), VarDecl("b", Type.INT))
    local = tuple(VarDecl(name, Type.INT) for name in ("x", "y", "t"))
    post = (BinaryOp(Op.GT, r, zero), BinaryOp(Op.EQ, r, initial))
    fn = Function(
        "gcd",
        params,
        (VarDecl("r", Type.INT),),
        local,
        (domain(a, b),),
        post,
        body,
        span=Span(1, 1, 14, 2),
    )

    entry, keep, leave = generator.generate(fn)
    assert entry.span == Span(1, 1, 1, 2)
    assert keep.span == leave.span == Span(7, 3, 7, 4)
    assert entry.id == "gcd/entry"
    assert entry.kind is VcKind.ENTRY
    assert keep.id == "gcd/loop@7/preserve"
    assert leave.id == "gcd/loop@7/exit"
    pre = "a >= 0 && b >= 0 && (a > 0 || b > 0)"
    inv = "x >= 0 && y >= 0 && (x > 0 || y > 0) && gcd(x, y) == gcd(a, b)"
    after = "y >= 0 && x % y >= 0 && (y > 0 || x % y > 0) && gcd(y, x % y) == gcd(a, b)"
    assert to_text(entry.formula, unicode=False) == f"{pre} ==> {pre} && gcd(a, b) == gcd(a, b)"
    assert to_text(keep.formula, unicode=False) == f"{inv} && y != 0 ==> {after}"
    assert (
        to_text(leave.formula, unicode=False) == f"{inv} && !(y != 0) ==> x > 0 && x == gcd(a, b)"
    )

    bare_loop = replace(loop, invariants=())
    bare_body = Seq((Assign("x", a), Assign("y", b), bare_loop, Assign("r", x)))
    entry, keep, leave = generator.generate(replace(fn, body=bare_body))
    assert entry.formula == keep.formula == TRUE
    assert to_text(leave.formula, unicode=False) == "!(y != 0) ==> x > 0 && x == gcd(a, b)"


def test_derivative_preservation_updates_coefficient_before_increment() -> None:
    d, p, i, k = map(Var, ("d", "p", "i", "k"))

    def coefficient(index: Var) -> BinaryOp:
        degree = BinaryOp(Op.ADD, index, one)
        return BinaryOp(Op.MUL, degree, Index(p, degree))

    size = Call(Builtin.LEN, (d,))
    prefix = conjoin([BinaryOp(Op.LE, zero, k), BinaryOp(Op.LT, k, i)])
    equation = BinaryOp(Op.EQ, Index(d, k), coefficient(k))
    inv = Quantified(Quantifier.FORALL, "k", Type.INT, implies(prefix, equation))
    step = Seq((IndexAssign("d", i, coefficient(i)), Assign("i", BinaryOp(Op.ADD, i, one))))
    loop = While(BinaryOp(Op.LT, i, size), (inv,), None, step)
    fn = Function(
        "derivative",
        (VarDecl("p", Type.POLY),),
        (VarDecl("d", Type.POLY),),
        (VarDecl("i", Type.INT),),
        (),
        (),
        loop,
    )
    _, keep, _ = generator.generate(fn)
    text = to_text(keep.formula, unicode=False)
    assert "store(d, i, (i + 1) * p[i + 1])[k]" in text
    assert "k < i + 1" in text


def test_order_and_unique_ids_for_loops_on_same_line() -> None:
    loops = tuple(
        While(Var("b"), (), None, Skip(), span=Span(line, col, line, col + 1))
        for line, col in [(2, 1), (2, 9), (3, 1)]
    )
    fn = Function("f", (), (), (), (), (), Seq(loops))
    conditions = generator.generate(fn)
    assert len({vc.id for vc in conditions}) == 7
    assert [vc.span for vc in conditions[1:]] == [loop.span for loop in loops for _ in range(2)]
    assert all(vc.formula == TRUE for vc in conditions)


def test_entry_combines_requires_and_ensures() -> None:
    a, b, c, d = map(Var, "abcd")
    fn = Function("f", (), (), (), (a, b), (c, d), Skip())
    assert generator.generate(fn)[0].formula == implies(conjoin([a, b]), conjoin([c, d]))


def test_assume_false_excludes_unreachable_assertion() -> None:
    body = Seq((Assume(FALSE), Assert(FALSE)))
    fn = Function("f", (), (), (), (), (FALSE,), body)
    assert generator.generate(fn)[0].formula == TRUE
    bad = Function("g", (), (), (), (), (), Assert(FALSE))
    assert generator.generate(bad)[0].formula == FALSE


def test_empty_loop_and_partial_correctness() -> None:
    for guard, exit_formula in ((TRUE, TRUE), (FALSE, FALSE)):
        loop = While(guard, (), None, Seq(()))
        fn = Function("f", (), (), (), (), (FALSE,), loop)
        entry, preserve, leave = generator.generate(fn)
        assert entry.formula == preserve.formula == TRUE
        assert leave.formula == exit_formula
        assert leave.span is None


def test_long_assignment_sequence() -> None:
    x, r = Var("x"), Var("r")
    increment = Assign("r", BinaryOp(Op.ADD, r, one))
    body = Seq((Assign("r", x),) + (increment,) * 510)
    fn = Function(
        "f",
        (VarDecl("x", Type.INT),),
        (VarDecl("r", Type.INT),),
        (),
        (),
        (BinaryOp(Op.GE, r, x),),
        body,
    )
    (entry,) = generator.generate(fn)
    assert free_vars(entry.formula) == {"x"}
    operators = []
    for node in postorder(entry.formula):
        match node:
            case BinaryOp(op, _, _):
                operators.append(op)
    assert operators == [Op.ADD] * 510 + [Op.GE]


def test_shared_postcondition_survives_repeated_empty_branches() -> None:
    body = Seq(tuple(If(Var("b"), Skip(), Skip()) for _ in range(100)))
    params = (VarDecl("b", Type.BOOL), VarDecl("q", Type.BOOL))
    for post in ((), (Var("q"),)):
        fn = Function("f", params, (), (), (), post, body)
        assert generator.generate(fn)[0].formula == conjoin(post)


def test_empty_branches_with_negated_guard_keep_the_postcondition() -> None:
    body = Seq(tuple(If(negate(Var("b")), Skip(), Skip()) for _ in range(12)))
    params = (VarDecl("b", Type.BOOL), VarDecl("x", Type.INT))
    post = BinaryOp(Op.EQ, Var("x"), Var("x"))
    fn = Function("f", params, (), (), (), (post,), body)
    (entry,) = generator.generate(fn)
    assert entry.formula == post
    assert to_text(entry.formula) == "x == x"
