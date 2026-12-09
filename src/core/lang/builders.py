from collections.abc import Sequence

from core.lang.models import BinaryOp, BinaryOperator, BoolLit, Expr, UnaryOp, UnaryOperator

TRUE = BoolLit(True)
FALSE = BoolLit(False)


def conjoin(formulas: Sequence[Expr]) -> Expr:
    """Build a left-nested conjunction, ``true`` for an empty sequence."""
    if not formulas:
        return TRUE
    result = formulas[0]
    for formula in formulas[1:]:
        result = BinaryOp(BinaryOperator.AND, result, formula)
    return result


def implies(premise: Expr, conclusion: Expr) -> Expr:
    return BinaryOp(BinaryOperator.IMPLIES, premise, conclusion)


def negate(formula: Expr) -> Expr:
    return UnaryOp(UnaryOperator.NOT, formula)
