from decimal import Decimal
from fractions import Fraction
from math import gcd
from typing import Never, assert_never

from core.interpreter.exceptions import RuntimeFault
from core.lang.exceptions import Diagnostic
from core.lang.models import (
    BinaryOp,
    BoolLit,
    Builtin,
    Call,
    Expr,
    Index,
    IntLit,
    Node,
    Quantified,
    Quantifier,
    Store,
    UnaryOp,
    UnaryOperator,
    Var,
)
from core.lang.models import BinaryOperator as Op
from core.solvers.models import Value
from shared.config import DEFAULT_QUANTIFIER_MAX_ITERATIONS


def fault(node: Node, message: str) -> Never:
    raise RuntimeFault([Diagnostic(message, node.span)])


def check_index(node: Node, poly: list[int], index: int) -> None:
    if not 0 <= index < len(poly):
        fault(node, f"Индекс {Decimal(index)} выходит за границы многочлена длины {len(poly)}")


def _binary(node: BinaryOp, left: Value, right: Value) -> Value:
    assert isinstance(left, (int, Fraction))
    assert isinstance(right, (int, Fraction))
    if node.op in (Op.DIV, Op.INT_DIV, Op.MOD) and right == 0:
        fault(node, "Деление на ноль")
    match node.op:
        case Op.ADD:
            return left + right
        case Op.SUB:
            return left - right
        case Op.MUL:
            return left * right
        case Op.DIV:
            return Fraction(left) / Fraction(right)
        case Op.INT_DIV | Op.MOD:
            assert isinstance(left, int)
            assert isinstance(right, int)
            quotient, remainder = divmod(left, abs(right))
            if node.op is Op.MOD:
                return remainder
            return quotient if right > 0 else -quotient
        case Op.LT:
            return left < right
        case Op.LE:
            return left <= right
        case Op.GT:
            return left > right
        case Op.GE:
            return left >= right
        case Op.EQ | Op.IFF:
            return left == right
        case Op.NE:
            return left != right
        case Op.AND | Op.OR | Op.IMPLIES:
            raise AssertionError("Short-circuit operators are evaluated separately")
        case _:
            assert_never(node.op)


def _call(node: Call, args: list[Value]) -> Value:
    first = args[0]
    match node.func:
        case Builtin.LEN:
            assert isinstance(first, list)
            return len(first)
        case Builtin.ZEROS:
            assert isinstance(first, int)
            try:
                return [0] * max(0, first)
            except (OverflowError, MemoryError):
                fault(node, "Слишком большая длина многочлена")
        case Builtin.ABS:
            assert isinstance(first, int)
            return abs(first)
        case Builtin.GCD:
            second = args[1]
            assert isinstance(first, int)
            assert isinstance(second, int)
            return gcd(first, second)
        case _:
            assert_never(node.func)


class Evaluator:
    """Evaluate type-checked expressions in the current state of a single run."""

    def __init__(
        self,
        state: dict[str, Value],
        quantifier_range: int,
        max_iterations: int = DEFAULT_QUANTIFIER_MAX_ITERATIONS,
    ) -> None:
        self.state = state
        self._quantifier_range = quantifier_range
        self._max_iterations = max_iterations
        self._iterations = 0
        self.max_quantifier_radius: int | None = None

    def read(self, node: Node, name: str) -> Value:
        if name not in self.state:
            fault(node, f"Переменная '{name}' не инициализирована")
        return self.state[name]

    def _radius(self) -> int:
        radius = max(0, self._quantifier_range)
        for value in self.state.values():
            if isinstance(value, list):
                radius = max(radius, len(value))
            elif isinstance(value, int) and not isinstance(value, bool):
                radius = max(radius, abs(value))
        return radius

    def evaluate(self, expr: Expr) -> Value:
        """Evaluate operands left to right with explicit frames and scoped bindings.

        A resumed quantifier either keeps the decisive result on the value stack
        or replaces it with the result for the next integer in its domain.
        """
        pending = [(expr, False)]
        values: list[Value] = []
        bindings: dict[str, list[int]] = {}
        radius: int | None = None
        while pending:
            node, ready = pending.pop()
            match node:
                case IntLit(value) | BoolLit(value):
                    values.append(value)
                case Var(name):
                    values.append(
                        bindings[name][-1] if bindings.get(name) else self.read(node, name)
                    )
                case UnaryOp(op, operand):
                    if not ready:
                        pending.extend(((node, True), (operand, False)))
                    else:
                        arg = values.pop()
                        assert isinstance(arg, (int, Fraction))
                        values.append(not arg if op is UnaryOperator.NOT else -arg)
                case BinaryOp(Op.AND | Op.OR | Op.IMPLIES, left, right):
                    if not ready:
                        pending.extend(((node, True), (left, False)))
                        continue
                    lhs = values.pop()
                    if node.op is Op.AND and not lhs:
                        values.append(False)
                    elif (node.op is Op.OR and lhs) or (node.op is Op.IMPLIES and not lhs):
                        values.append(True)
                    else:
                        pending.append((right, False))
                case BinaryOp(_, left, right):
                    if not ready:
                        pending.extend(((node, True), (right, False), (left, False)))
                    else:
                        rhs = values.pop()
                        values.append(_binary(node, values.pop(), rhs))
                case Index(target, index) | Store(target, index, _):
                    if not ready:
                        pending.append((node, True))
                        if isinstance(node, Store):
                            pending.append((node.value, False))
                        pending.extend(((index, False), (target, False)))
                    else:
                        item = values.pop() if isinstance(node, Store) else None
                        position, poly = values.pop(), values.pop()
                        assert isinstance(poly, list)
                        assert isinstance(position, int)
                        check_index(node, poly, position)
                        if item is None:
                            values.append(poly[position])
                        else:
                            assert isinstance(item, int)
                            updated = poly.copy()
                            updated[position] = item
                            values.append(updated)
                case Call(_, args):
                    if not ready:
                        pending.append((node, True))
                        pending.extend((child, False) for child in reversed(args))
                    else:
                        values_for_call = values[-len(args) :]
                        del values[-len(args) :]
                        values.append(_call(node, values_for_call))
                case Quantified(quantifier, name, _, body):
                    if radius is None:
                        radius = self._radius()
                        self.max_quantifier_radius = max(self.max_quantifier_radius or 0, radius)
                    if not ready:
                        bindings.setdefault(name, []).append(-radius)
                    else:
                        decisive = quantifier is Quantifier.EXISTS
                        if values[-1] is decisive or bindings[name][-1] == radius:
                            bindings[name].pop()
                            continue
                        values.pop()
                        bindings[name][-1] += 1
                    if self._iterations >= self._max_iterations:
                        fault(
                            node,
                            f"Превышен лимит перебора кванторов ({self._max_iterations}). "
                            f"Проверка при R = {Decimal(radius)} не завершена.",
                        )
                    self._iterations += 1
                    pending.extend(((node, True), (body, False)))
                case _:
                    assert_never(node)
        return values.pop()
