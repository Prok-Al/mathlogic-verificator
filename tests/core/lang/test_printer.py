import pytest

from core.lang.builders import conjoin
from core.lang.models import (
    BinaryOp,
    BinaryOperator,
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
    UnaryOp,
    UnaryOperator,
    Var,
)
from core.lang.printer import to_text

a, b, c = Var("a"), Var("b"), Var("c")
x, y, z = Var("x"), Var("y"), Var("z")
k, p = Var("k"), Var("p")


def op(operator: BinaryOperator, left: Expr, right: Expr) -> BinaryOp:
    return BinaryOp(operator, left, right)


@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        (op(BinaryOperator.OR, a, op(BinaryOperator.AND, b, c)), "a || b && c"),
        (op(BinaryOperator.AND, op(BinaryOperator.OR, a, b), c), "(a || b) && c"),
        (op(BinaryOperator.IMPLIES, a, op(BinaryOperator.IMPLIES, b, c)), "a ==> b ==> c"),
        (op(BinaryOperator.IMPLIES, op(BinaryOperator.IMPLIES, a, b), c), "(a ==> b) ==> c"),
        (op(BinaryOperator.SUB, op(BinaryOperator.SUB, x, y), z), "x - y - z"),
        (op(BinaryOperator.SUB, x, op(BinaryOperator.SUB, y, z)), "x - (y - z)"),
        (UnaryOp(UnaryOperator.NEG, op(BinaryOperator.MUL, x, y)), "-(x * y)"),
        (op(BinaryOperator.MUL, UnaryOp(UnaryOperator.NEG, x), y), "-x * y"),
        (op(BinaryOperator.EQ, op(BinaryOperator.LT, a, b), c), "(a < b) == c"),
        (UnaryOp(UnaryOperator.NOT, op(BinaryOperator.EQ, a, b)), "!(a == b)"),
        (op(BinaryOperator.MOD, x, op(BinaryOperator.INT_DIV, y, z)), "x % (y div z)"),
        (Index(p, op(BinaryOperator.ADD, k, IntLit(1))), "p[k + 1]"),
        (Call(Builtin.GCD, (x, y)), "gcd(x, y)"),
        (Store(p, IntLit(0), IntLit(-1)), "store(p, 0, -1)"),
        (BoolLit(True), "true"),
    ],
)
def test_ascii_rendering_uses_minimal_parentheses(expr: Expr, expected: str) -> None:
    assert to_text(expr, unicode=False) == expected


def test_quantifier_inside_binary_operator_is_parenthesized() -> None:
    quantified = Quantified(Quantifier.FORALL, "k", Type.INT, op(BinaryOperator.GT, k, x))

    assert to_text(op(BinaryOperator.AND, a, quantified), unicode=False) == (
        "a && (forall k: int :: k > x)"
    )


def test_unicode_rendering() -> None:
    body = op(
        BinaryOperator.IMPLIES,
        op(BinaryOperator.LE, IntLit(0), k),
        op(BinaryOperator.NE, Index(p, k), IntLit(0)),
    )
    expr = Quantified(Quantifier.FORALL, "k", Type.INT, body)

    assert to_text(expr) == "∀ k: int :: 0 ≤ k → p[k] ≠ 0"


def test_conjoin() -> None:
    assert to_text(conjoin([])) == "true"
    assert to_text(conjoin([a, b, c]), unicode=False) == "a && b && c"


@pytest.mark.parametrize(("unicode", "symbol"), [(True, "↔"), (False, "<==>")])
def test_deep_equivalence_chain(unicode: bool, symbol: str) -> None:
    expr: Expr = a
    for _ in range(1199):
        expr = op(BinaryOperator.IFF, expr, a)

    assert to_text(expr, unicode) == f" {symbol} ".join(["a"] * 1200)


def test_shared_expression_uses_parentheses_for_each_position() -> None:
    shared = op(BinaryOperator.IMPLIES, a, b)

    assert to_text(op(BinaryOperator.IMPLIES, shared, shared)) == "(a → b) → a → b"


def test_display_budget_counts_repeated_terms_and_parentheses() -> None:
    term: Expr = a
    for _ in range(10):
        term = op(BinaryOperator.EQ, term, term)
    text = to_text(term)
    assert to_text(term, max_chars=len(text)) == text
    assert to_text(term, max_chars=len(text) - 1) == "…"


def test_deep_nested_operands_keep_parentheses() -> None:
    expr: Expr = a
    for _ in range(1200):
        expr = UnaryOp(UnaryOperator.NOT, op(BinaryOperator.AND, b, expr))

    assert to_text(expr) == "¬(b ∧ " * 1200 + "a" + ")" * 1200
