from core.lang.models import (
    BinaryOp,
    Builtin,
    Call,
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
from core.wp.substitution import ExpressionIndex, free_vars, map_children, postorder, substitute

x, k, p = Var("x"), Var("k"), Var("p")
one = IntLit(1)


def test_structural_keys_ignore_spans_but_preserve_operand_order() -> None:
    index = ExpressionIndex()
    key = index.key(BinaryOp(Op.SUB, x, one))
    assert index.key(BinaryOp(Op.SUB, Var("x", span=Span(1, 1, 1, 2)), one)) == key
    assert index.key(BinaryOp(Op.SUB, one, x)) != key


def test_children_keep_locations_and_do_not_rewrite_grandchildren() -> None:
    span = Span(1, 1, 1, 10)
    expr = BinaryOp(Op.ADD, x, Index(p, x), span=span)
    result = map_children(expr, lambda e: one if e == x else e)
    assert result == BinaryOp(Op.ADD, one, Index(p, x))
    assert result.span == span


def test_replacement_is_simultaneous_and_not_recursive() -> None:
    replacement = BinaryOp(Op.ADD, x, one)
    assert substitute(BinaryOp(Op.MUL, x, x), "x", replacement) == BinaryOp(
        Op.MUL, replacement, replacement
    )


def test_quantified_name_is_bound() -> None:
    expr = Quantified(Quantifier.EXISTS, "k", Type.INT, BinaryOp(Op.GT, k, x))
    assert free_vars(expr) == {"x"}
    assert substitute(expr, "k", one) == expr
    assert substitute(expr, "unused", k) == expr


def test_alpha_renaming_avoids_capture() -> None:
    expr = Quantified(Quantifier.FORALL, "k", Type.INT, BinaryOp(Op.GT, k, x))
    replacement = BinaryOp(Op.ADD, k, one)
    changed = substitute(expr, "x", replacement)
    assert changed == Quantified(
        Quantifier.FORALL, "k_1", Type.INT, BinaryOp(Op.GT, Var("k_1"), replacement)
    )
    assert free_vars(changed) == {"k"}


def test_fresh_name_avoids_inner_binders_and_replacement_names() -> None:
    body = Quantified(Quantifier.EXISTS, "k_1", Type.INT, BinaryOp(Op.EQ, k, x))
    expr = Quantified(Quantifier.FORALL, "k", Type.INT, body)
    value = BinaryOp(Op.ADD, k, Var("k_2"))
    result = substitute(expr, "x", value)
    expected = Quantified(Quantifier.EXISTS, "k_1", Type.INT, BinaryOp(Op.EQ, Var("k_3"), value))
    assert result == Quantified(Quantifier.FORALL, "k_3", Type.INT, expected)


def test_store_and_call() -> None:
    expr = Store(p, x, Call(Builtin.ABS, (Index(p, x),)))
    assert free_vars(expr) == {"p", "x"}
    assert substitute(expr, "x", k) == Store(p, k, Call(Builtin.ABS, (Index(p, k),)))
    assert substitute(expr, "p", Var("q")) == Store(
        Var("q"), x, Call(Builtin.ABS, (Index(Var("q"), x),))
    )


def test_substitution_in_shared_unary_operand() -> None:
    arg = UnaryOp(UnaryOperator.NEG, x)
    expr = BinaryOp(Op.ADD, arg, arg)
    assert list(postorder(expr)) == [x, arg, expr]
    changed = substitute(expr, "x", k)
    negative = UnaryOp(UnaryOperator.NEG, k)
    assert changed == BinaryOp(Op.ADD, negative, negative)
    assert len(list(postorder(changed))) == 3


def test_substitution_respects_different_scopes_of_shared_expression() -> None:
    shared = BinaryOp(Op.GT, k, x)
    bound = Quantified(Quantifier.FORALL, "k", Type.INT, shared)
    expr = BinaryOp(Op.AND, bound, shared)
    assert substitute(expr, "k", one) == BinaryOp(Op.AND, bound, BinaryOp(Op.GT, one, x))
