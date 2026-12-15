from collections.abc import Iterable, Iterator
from dataclasses import replace
from typing import assert_never

from core.lang.builders import FALSE, TRUE, negate
from core.lang.models import (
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
from core.wp.substitution import free_vars, map_children, postorder


def _dual(q: Quantified) -> Quantified:
    other = Quantifier.EXISTS if q.quantifier is Quantifier.FORALL else Quantifier.FORALL
    return replace(q, quantifier=other)


def _wrap(prefix: list[Quantified], body: Expr) -> Expr:
    for binder in reversed(prefix):
        body = replace(binder, body=body)
    return body


def _not(expr: Expr) -> Expr:
    prefix = []
    while True:
        match expr:
            case Quantified(body=inner):
                prefix.append(_dual(expr))
                expr = inner
            case _:
                break
    match expr:
        case BoolLit(value):
            body: Expr = FALSE if value else TRUE
        case UnaryOp(UnaryOperator.NOT, operand):
            body = operand
        case _:
            body = negate(expr)
    return _wrap(prefix, body)


def _lift(expr: BinaryOp) -> Expr:
    """Move independent binders out, reversing polarity in an implication's premise."""
    left, right = expr.left, expr.right
    prefix: list[Quantified] = []
    while True:
        match left, right:
            case Quantified(var=name, body=inner), _ if name not in free_vars(right):
                prefix.append(_dual(left) if expr.op is BinaryOperator.IMPLIES else left)
                left = inner
            case _, Quantified(var=name, body=inner) if name not in free_vars(left):
                prefix.append(right)
                right = inner
            case _:
                break
    if not prefix:
        return expr
    return _wrap(prefix, replace(expr, left=left, right=right))


def _terms(expr: Expr, op: BinaryOperator) -> Iterator[Expr]:
    pending = [expr]
    seen: set[int] = set()
    while pending:
        item = pending.pop()
        if id(item) in seen:
            continue
        seen.add(id(item))
        match item:
            case BinaryOp(operator, left, right) if operator == op:
                pending.extend((right, left))
            case _:
                yield item


def _unique(terms: Iterable[Expr]) -> Iterator[Expr]:
    """Intern shallow node shapes to compare deep terms without recursive dataclass hashes."""
    shapes: dict[Expr, int] = {}
    indices: dict[int, int] = {}
    seen: set[int] = set()

    def child_index(child: Expr) -> IntLit:
        return IntLit(indices[id(child)])

    for term in terms:
        for node in postorder(term):
            if id(node) not in indices:
                shape = map_children(node, child_index)
                indices[id(node)] = shapes.setdefault(shape, len(shapes))
        index = indices[id(term)]
        if index not in seen:
            seen.add(index)
            yield term


def _same(left: Expr, right: Expr) -> bool:
    """Compare shared or independently built trees without recursive equality."""
    return left is right or len(list(_unique((left, right)))) == 1


def _flatten(expr: BinaryOp) -> Expr:
    op = expr.op
    identity, absorbing = (TRUE, FALSE) if op is BinaryOperator.AND else (FALSE, TRUE)
    if expr.left == absorbing or expr.right == absorbing:
        return absorbing
    if expr.left == identity or expr.left is expr.right:
        return expr.right
    if expr.right == identity:
        return expr.left
    terms = _unique(_terms(expr, op))
    result = next(terms)
    for term in terms:
        result = _lift(BinaryOp(op, result, term, span=expr.span))
    return result


def _fold(expr: Expr) -> Expr:
    match expr:
        case BinaryOp(BinaryOperator.AND | BinaryOperator.OR):
            return _flatten(expr)
        case UnaryOp(UnaryOperator.NOT, operand):
            return _not(operand)
        case BinaryOp(BinaryOperator.IMPLIES, a, b):
            if a == FALSE or b == TRUE:
                return TRUE
            if a == TRUE:
                return b
            if b == FALSE:
                return _not(a)
            return _lift(expr)
        case BinaryOp(BinaryOperator.IFF, a, b):
            if a == TRUE:
                return b
            if b == TRUE:
                return a
            if a == FALSE:
                return _not(b)
            if b == FALSE:
                return _not(a)
            return expr
        case (
            IntLit()
            | BoolLit()
            | Var()
            | UnaryOp()
            | BinaryOp()
            | Call()
            | Index()
            | Store()
            | Quantified()
        ):
            return expr
        case _:
            assert_never(expr)


def simplify(expr: Expr) -> Expr:
    """Simplify each shared subtree once and lift quantifiers without variable capture."""
    results: dict[int, Expr] = {}

    def reduced(child: Expr) -> Expr:
        return results[id(child)]

    for node in postorder(expr):
        match node:
            case BinaryOp(
                BinaryOperator.AND,
                BinaryOp(BinaryOperator.IMPLIES, guard, yes),
                BinaryOp(BinaryOperator.IMPLIES, UnaryOp(UnaryOperator.NOT, other), no),
            ) if _same(guard, other) and _same(reduced(yes), reduced(no)):
                results[id(node)] = reduced(yes)
            case _:
                results[id(node)] = _fold(map_children(node, reduced))
    return results[id(expr)]
