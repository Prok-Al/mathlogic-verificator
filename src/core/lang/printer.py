from dataclasses import dataclass
from decimal import Decimal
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


def to_text(expr: Expr, unicode: bool = True, *, max_chars: int | None = None) -> str:
    """Render an expression as source text with the minimal set of parentheses.

    Return an ellipsis instead of a partial formula when a display budget is exceeded.
    """
    return _Printer(unicode).render(expr, max_chars)


type _Part = str | tuple[Expr, int]


@dataclass(frozen=True, slots=True)
class _End:
    key: int
    level: int
    start: int


class _Printer:
    def __init__(self, unicode: bool) -> None:
        self._unicode = unicode

    def render(self, expr: Expr, max_chars: int | None) -> str:
        """Emit tokens iteratively, reusing shared ranges without their outer parentheses."""
        output: list[str] = []
        size = 0
        rendered: dict[int, tuple[int, slice]] = {}
        pending: list[_Part | _End] = [(expr, QUANTIFIER_LEVEL)]
        while pending:
            if max_chars is not None and size > max_chars:
                return "…"
            part = pending.pop()
            if isinstance(part, str):
                output.append(part)
                size += len(part)
                continue
            if isinstance(part, _End):
                rendered[part.key] = part.level, slice(part.start, len(output))
                continue

            node, minimum = part
            key = id(node)
            if key in rendered:
                level, span = rendered[key]
                text = "".join(output[span])
                output.append(f"({text})" if level < minimum else text)
                size += len(output[-1])
                continue

            level, parts = self._parts(node)
            if level < minimum:
                output.append("(")
                size += 1
                pending.append(")")
            pending.append(_End(key, level, len(output)))
            pending.extend(reversed(parts))
        return "".join(output)

    def _parts(self, expr: Expr) -> tuple[int, tuple[_Part, ...]]:
        match expr:
            case IntLit(value=value):
                level = UNARY_LEVEL if value < 0 else ATOM_LEVEL
                return level, (str(Decimal(value)),)
            case BoolLit(value=value):
                return ATOM_LEVEL, ("true" if value else "false",)
            case Var(name=name):
                return ATOM_LEVEL, (name,)
            case UnaryOp(op=op, operand=operand):
                return UNARY_LEVEL, (self._unary_symbol(op), (operand, UNARY_LEVEL))
            case BinaryOp(op=op, left=left, right=right):
                return self._binary(op, left, right)
            case Quantified(quantifier=quantifier, var=var, var_type=var_type, body=body):
                head = self._quantifier_symbol(quantifier)
                prefix = f"{head} {var}: {var_type.value} :: "
                return QUANTIFIER_LEVEL, (prefix, (body, QUANTIFIER_LEVEL))
            case Index(target=target, index=index):
                return POSTFIX_LEVEL, ((target, POSTFIX_LEVEL), "[", (index, QUANTIFIER_LEVEL), "]")
            case Call(func=func, args=args):
                return ATOM_LEVEL, self._call(func.value, args)
            case Store(target=target, index=index, value=value):
                return ATOM_LEVEL, self._call("store", (target, index, value))
            case _:
                assert_never(expr)

    def _call(self, name: str, args: tuple[Expr, ...]) -> tuple[_Part, ...]:
        parts: list[_Part] = [f"{name}("]
        for index, arg in enumerate(args):
            if index:
                parts.append(", ")
            parts.append((arg, QUANTIFIER_LEVEL))
        parts.append(")")
        return tuple(parts)

    def _binary(self, op: BinaryOperator, left: Expr, right: Expr) -> tuple[int, tuple[_Part, ...]]:
        level = BINARY_LEVELS[op]
        if op is BinaryOperator.IMPLIES:
            left_level, right_level = level + 1, level
        elif op in COMPARISON_OPERATORS:
            left_level, right_level = level + 1, level + 1
        else:
            left_level, right_level = level, level + 1
        symbol = UNICODE_BINARY.get(op, op.value) if self._unicode else op.value
        return level, ((left, left_level), f" {symbol} ", (right, right_level))

    def _unary_symbol(self, op: UnaryOperator) -> str:
        return UNICODE_UNARY.get(op, op.value) if self._unicode else op.value

    def _quantifier_symbol(self, quantifier: Quantifier) -> str:
        return UNICODE_QUANTIFIERS[quantifier] if self._unicode else quantifier.value
