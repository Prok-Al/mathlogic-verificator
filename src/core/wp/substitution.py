from collections.abc import Callable, Iterator
from dataclasses import replace
from typing import assert_never

from core.lang.models import (
    BinaryOp,
    BoolLit,
    Call,
    Expr,
    Index,
    IntLit,
    Quantified,
    Store,
    UnaryOp,
    Var,
)


def map_children(expr: Expr, transform: Callable[[Expr], Expr]) -> Expr:
    """Apply a transformation to the immediate children without losing source spans."""
    match expr:
        case IntLit() | BoolLit() | Var():
            return expr
        case UnaryOp(_, operand):
            return replace(expr, operand=transform(operand))
        case BinaryOp(_, left, right):
            return replace(expr, left=transform(left), right=transform(right))
        case Quantified(body=body):
            return replace(expr, body=transform(body))
        case Call(args=args):
            return replace(expr, args=tuple(map(transform, args)))
        case Index(target, index):
            return replace(expr, target=transform(target), index=transform(index))
        case Store(target, index, value):
            return replace(
                expr, target=transform(target), index=transform(index), value=transform(value)
            )
        case _:
            assert_never(expr)


def _children(expr: Expr) -> tuple[Expr, ...]:
    match expr:
        case IntLit() | BoolLit() | Var():
            return ()
        case Quantified(body=body):
            return (body,)
        case UnaryOp(_, operand):
            return (operand,)
        case BinaryOp(_, left, right):
            return left, right
        case Call(args=args):
            return args
        case Index(target, index):
            return target, index
        case Store(target, index, value):
            return target, index, value
        case _:
            assert_never(expr)


def postorder(expr: Expr) -> Iterator[Expr]:
    """Visit shared subtrees once, with each child preceding its parents."""
    pending = [(expr, False)]
    seen: set[int] = set()
    while pending:
        node, ready = pending.pop()
        if id(node) in seen:
            continue
        if ready:
            seen.add(id(node))
            yield node
        else:
            pending.append((node, True))
            pending.extend((child, False) for child in reversed(_children(node)))


class ExpressionIndex:
    """Assign equal IDs to equal trees without hashing recursively or comparing spans."""

    def __init__(self) -> None:
        self._shapes: dict[Expr, int] = {}

    def key(self, expr: Expr) -> int:
        indices: dict[int, int] = {}

        def child_index(child: Expr) -> IntLit:
            return IntLit(indices[id(child)])

        for node in postorder(expr):
            shape = map_children(node, child_index)
            indices[id(node)] = self._shapes.setdefault(shape, len(self._shapes))
        return indices[id(expr)]


def _names(expr: Expr, *, include_bound: bool) -> frozenset[str]:
    names: dict[int, frozenset[str]] = {}
    for node in postorder(expr):
        match node:
            case Var(name):
                result = frozenset({name})
            case Quantified(_, name, _, body):
                inner = names[id(body)]
                result = inner | {name} if include_bound else inner - {name}
            case IntLit() | BoolLit() | UnaryOp() | BinaryOp() | Call() | Index() | Store():
                result = frozenset(n for child in _children(node) for n in names[id(child)])
            case _:
                assert_never(node)
        names[id(node)] = result
    return names[id(expr)]


def free_vars(expr: Expr) -> frozenset[str]:
    return _names(expr, include_bound=False)


def substitute(expr: Expr, name: str, replacement: Expr) -> Expr:
    """Replace free occurrences, renaming conflicting binders before visiting their bodies."""
    free = free_vars(replacement)
    results: dict[int, Expr] = {}
    renamed_bodies: list[Expr] = []
    pending: list[tuple[Expr, Expr | None]] = [(expr, None)]

    def rewritten(child: Expr) -> Expr:
        return results[id(child)]

    while pending:
        node, prepared = pending.pop()
        key = id(node)
        if key in results:
            continue
        if prepared is not None:
            children = _children(prepared)
            if all(rewritten(child) is child for child in children):
                results[key] = prepared
            else:
                results[key] = map_children(prepared, rewritten)
            continue

        current = node
        match node:
            case Var(variable):
                results[key] = replacement if variable == name else node
                continue
            case Quantified(_, binder, _, body):
                if binder == name:
                    results[key] = node
                    continue
                if binder in free and name in free_vars(body):
                    used = _names(body, include_bound=True) | _names(
                        replacement, include_bound=True
                    )
                    index = 1
                    while f"{binder}_{index}" in used:
                        index += 1
                    fresh = f"{binder}_{index}"
                    renamed = substitute(body, binder, Var(fresh))
                    renamed_bodies.append(renamed)
                    current = replace(node, var=fresh, body=renamed)
            case IntLit() | BoolLit() | UnaryOp() | BinaryOp() | Call() | Index() | Store():
                pass
            case _:
                assert_never(node)
        pending.append((node, current))
        pending.extend((child, None) for child in reversed(_children(current)))
    return results[id(expr)]
