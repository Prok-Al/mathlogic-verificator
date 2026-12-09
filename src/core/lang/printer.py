from typing import assert_never

from core.lang.models import (
    COMPARISON_OPERATORS,
    BinaryOp,
    BinaryOperator,
    BoolLit,
    Call,
    Expr,
    Index,
    IntLit,
    Quantified,
    Quantifier,
    Store,
    UnaryOp,
    UnaryOperator,
    Var,
)

QUANTIFIER_LEVEL = 0
UNARY_LEVEL = 8
POSTFIX_LEVEL = 9
ATOM_LEVEL = 10

BINARY_LEVELS: dict[BinaryOperator, int] = {
    BinaryOperator.IFF: 1,
    BinaryOperator.IMPLIES: 2,
    BinaryOperator.OR: 3,
    BinaryOperator.AND: 4,
    BinaryOperator.EQ: 5,
    BinaryOperator.NE: 5,
    BinaryOperator.LT: 5,
    BinaryOperator.LE: 5,
    BinaryOperator.GT: 5,
    BinaryOperator.GE: 5,
    BinaryOperator.ADD: 6,
    BinaryOperator.SUB: 6,
    BinaryOperator.MUL: 7,
    BinaryOperator.DIV: 7,
    BinaryOperator.INT_DIV: 7,
    BinaryOperator.MOD: 7,
}

UNICODE_BINARY: dict[BinaryOperator, str] = {
    BinaryOperator.AND: "∧",
    BinaryOperator.OR: "∨",
    BinaryOperator.IMPLIES: "→",
    BinaryOperator.IFF: "↔",
    BinaryOperator.NE: "≠",
    BinaryOperator.LE: "≤",
    BinaryOperator.GE: "≥",
}

UNICODE_UNARY: dict[UnaryOperator, str] = {UnaryOperator.NOT: "¬"}

UNICODE_QUANTIFIERS: dict[Quantifier, str] = {
    Quantifier.FORALL: "∀",
    Quantifier.EXISTS: "∃",
}


def to_text(expr: Expr, unicode: bool = True) -> str:
    """Render an expression as source text with the minimal set of parentheses.

    The output is valid input for the parser in both modes.
    """
    return _Printer(unicode).render(expr)


class _Printer:
    def __init__(self, unicode: bool) -> None:
        self._unicode = unicode

    def render(self, expr: Expr) -> str:
        text, _ = self._visit(expr)
        return text

    def _visit(self, expr: Expr) -> tuple[str, int]:
        match expr:
            case IntLit(value=value):
                return str(value), UNARY_LEVEL if value < 0 else ATOM_LEVEL
            case BoolLit(value=value):
                return ("true" if value else "false"), ATOM_LEVEL
            case Var(name=name):
                return name, ATOM_LEVEL
            case UnaryOp(op=op, operand=operand):
                return f"{self._unary_symbol(op)}{self._wrap(operand, UNARY_LEVEL)}", UNARY_LEVEL
            case BinaryOp(op=op, left=left, right=right):
                return self._binary(op, left, right)
            case Quantified(quantifier=quantifier, var=var, var_type=var_type, body=body):
                head = self._quantifier_symbol(quantifier)
                return f"{head} {var}: {var_type.value} :: {self.render(body)}", QUANTIFIER_LEVEL
            case Index(target=target, index=index):
                return f"{self._wrap(target, POSTFIX_LEVEL)}[{self.render(index)}]", POSTFIX_LEVEL
            case Call(func=func, args=args):
                rendered = ", ".join(self.render(arg) for arg in args)
                return f"{func.value}({rendered})", ATOM_LEVEL
            case Store(target=target, index=index, value=value):
                rendered = ", ".join(self.render(part) for part in (target, index, value))
                return f"store({rendered})", ATOM_LEVEL
            case _:
                assert_never(expr)

    def _binary(self, op: BinaryOperator, left: Expr, right: Expr) -> tuple[str, int]:
        level = BINARY_LEVELS[op]
        if op is BinaryOperator.IMPLIES:
            left_level, right_level = level + 1, level
        elif op in COMPARISON_OPERATORS:
            left_level, right_level = level + 1, level + 1
        else:
            left_level, right_level = level, level + 1
        symbol = UNICODE_BINARY.get(op, op.value) if self._unicode else op.value
        text = f"{self._wrap(left, left_level)} {symbol} {self._wrap(right, right_level)}"
        return text, level

    def _wrap(self, expr: Expr, minimal_level: int) -> str:
        text, level = self._visit(expr)
        return text if level >= minimal_level else f"({text})"

    def _unary_symbol(self, op: UnaryOperator) -> str:
        return UNICODE_UNARY.get(op, op.value) if self._unicode else op.value

    def _quantifier_symbol(self, quantifier: Quantifier) -> str:
        return UNICODE_QUANTIFIERS[quantifier] if self._unicode else quantifier.value
