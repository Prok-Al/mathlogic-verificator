from collections.abc import Mapping
from dataclasses import dataclass
from decimal import Decimal
from operator import add, eq, ge, gt, le, lt, mul, ne, sub, truediv
from typing import assert_never

import z3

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

ARITHMETIC_OPERATIONS = {
    BinaryOperator.ADD: add,
    BinaryOperator.SUB: sub,
    BinaryOperator.MUL: mul,
    BinaryOperator.DIV: truediv,
    BinaryOperator.INT_DIV: truediv,
    BinaryOperator.MOD: lambda left, right: left % right,
    BinaryOperator.LT: lt,
    BinaryOperator.LE: le,
    BinaryOperator.GT: gt,
    BinaryOperator.GE: ge,
}
EQUALITY_OPERATIONS = {BinaryOperator.EQ: eq, BinaryOperator.NE: ne}
LOGICAL_OPERATIONS = {
    BinaryOperator.AND: z3.And,
    BinaryOperator.OR: z3.Or,
    BinaryOperator.IMPLIES: z3.Implies,
    BinaryOperator.IFF: eq,
}


@dataclass(frozen=True, slots=True)
class PolyTerm:
    coefficients: z3.ArrayRef
    length: z3.ArithRef


type Term = z3.ArithRef | z3.BoolRef | PolyTerm


class Translator:
    def __init__(self, context: z3.Context, env: Mapping[str, Type]) -> None:
        self._context = context
        self.variables = {
            name: self._variable(f"v{index}", var_type)
            for index, (name, var_type) in enumerate(env.items())
        }
        self.ground_gcd_calls: set[z3.ArithRef] = set()
        self.has_quantified_gcd = False
        integers = z3.IntSort(ctx=context)
        self.gcd = z3.Function("gcd", integers, integers, integers)

    def formula(self, expr: Expr) -> z3.BoolRef:
        return self._translate(expr)

    def assumptions(self) -> list[z3.BoolRef]:
        return [
            variable.length >= 0
            for variable in self.variables.values()
            if isinstance(variable, PolyTerm)
        ]

    def _variable(self, name: str, var_type: Type) -> Term:
        match var_type:
            case Type.INT:
                return z3.Int(name, ctx=self._context)
            case Type.RAT:
                return z3.Real(name, ctx=self._context)
            case Type.BOOL:
                return z3.Bool(name, ctx=self._context)
            case Type.POLY:
                integers = z3.IntSort(ctx=self._context)
                return PolyTerm(
                    z3.Array(f"{name}_coeffs", integers, integers),
                    z3.Int(f"{name}_len", ctx=self._context),
                )
            case _:
                assert_never(var_type)

    def _translate(self, expr: Expr) -> Term:
        """Reuse shared terms only within the same quantifier scope."""
        pending: list[tuple[Expr, Mapping[str, z3.ArithRef], int | None]] = [(expr, {}, None)]
        values: list[Term] = []
        memo: dict[int, Term] = {}
        outer_scopes: list[dict[int, Term]] = []
        while pending:
            node, scope, arity = pending.pop()
            if arity is None:
                if id(node) in memo:
                    values.append(memo[id(node)])
                    continue
                if isinstance(node, Quantified):
                    if node.var_type is not Type.INT:
                        raise ValueError("Квантор поддерживает только целочисленные переменные")
                    scope = {**scope, node.var: z3.FreshInt("q", ctx=self._context)}
                    outer_scopes.append(memo)
                    memo = {}
                children = _children(node)
                pending.append((node, scope, len(children)))
                pending.extend((child, scope, None) for child in reversed(children))
            else:
                terms = tuple(values[-arity:]) if arity else ()
                if arity:
                    del values[-arity:]
                if isinstance(node, Quantified):
                    memo = outer_scopes.pop()
                term = self._combine(node, scope, terms)
                memo[id(node)] = term
                values.append(term)
        return values.pop()

    def _combine(
        self, node: Expr, scope: Mapping[str, z3.ArithRef], terms: tuple[Term, ...]
    ) -> Term:
        match node:
            case IntLit(value):
                return z3.IntVal(Decimal(value), ctx=self._context)
            case BoolLit(value):
                return z3.BoolVal(value, ctx=self._context)
            case Var(name):
                return scope[name] if name in scope else self.variables[name]
            case UnaryOp(op, _):
                return _negate(terms[0]) if op is UnaryOperator.NEG else z3.Not(terms[0])
            case BinaryOp(op, _, _):
                return self._binary(op, terms[0], terms[1])
            case Quantified(quantifier, name, _, _):
                quantify = z3.ForAll if quantifier is Quantifier.FORALL else z3.Exists
                return quantify([scope[name]], terms[0])
            case Index():
                return z3.Select(_polynomial(terms[0]).coefficients, terms[1])
            case Store():
                poly = _polynomial(terms[0])
                return PolyTerm(z3.Store(poly.coefficients, terms[1], terms[2]), poly.length)
            case Call():
                return self._call(node, terms, scope)
            case _:
                assert_never(node)

    def _binary(self, op: BinaryOperator, left: Term, right: Term) -> Term:
        if op in LOGICAL_OPERATIONS:
            return LOGICAL_OPERATIONS[op](left, right)
        if op in EQUALITY_OPERATIONS:
            return EQUALITY_OPERATIONS[op](*_same_arithmetic_sort(left, right))
        if op is BinaryOperator.DIV:
            return _real(left) / _real(right)
        return ARITHMETIC_OPERATIONS[op](*_same_arithmetic_sort(left, right))

    def _call(self, node: Call, terms: tuple[Term, ...], scope: Mapping[str, z3.ArithRef]) -> Term:
        match node.func:
            case Builtin.LEN:
                (poly,) = terms
                return _polynomial(poly).length
            case Builtin.ZEROS:
                (length,) = terms
                coefficients = z3.K(z3.IntSort(ctx=self._context), 0)
                return PolyTerm(coefficients, _nonnegative_length(length))
            case Builtin.ABS:
                (value,) = terms
                return _absolute(value)
            case Builtin.GCD:
                a, b = terms
                call = self.gcd(_absolute(a), _absolute(b))
                if scope and _uses_bound_variable(node, scope):
                    self.has_quantified_gcd = True
                else:
                    self.ground_gcd_calls.add(call)
                return call
            case _:
                assert_never(node.func)


def _uses_bound_variable(call: Call, scope: Mapping[str, z3.ArithRef]) -> bool:
    """Check whether either GCD argument refers to an enclosing quantifier."""
    pending = list(call.args)
    seen: set[int] = set()
    while pending:
        expr = pending.pop()
        if id(expr) in seen:
            continue
        seen.add(id(expr))
        match expr:
            case Var(name) if name in scope:
                return True
            case _:
                pending.extend(_children(expr))
    return False


def _polynomial(term: Term) -> PolyTerm:
    if isinstance(term, PolyTerm):
        return term
    raise TypeError("Ожидался многочлен")


def _nonnegative_length(size: z3.ArithRef) -> z3.ArithRef:
    return z3.If(size > 0, size, 0)


def _negate(term: z3.ArithRef) -> z3.ArithRef:
    return -term


def _absolute(term: z3.ArithRef) -> z3.ArithRef:
    return z3.If(term >= 0, term, -term)


def _real(term: z3.ArithRef) -> z3.ArithRef:
    return z3.ToReal(term) if z3.is_int(term) else term


def _same_arithmetic_sort(left: Term, right: Term) -> tuple[Term, Term]:
    if z3.is_real(left) or z3.is_real(right):
        return _real(left), _real(right)
    return left, right


def _children(expr: Expr) -> tuple[Expr, ...]:
    match expr:
        case IntLit() | BoolLit() | Var():
            return ()
        case Quantified(body=child) | UnaryOp(operand=child):
            return (child,)
        case BinaryOp(left=left, right=right) | Index(target=left, index=right):
            return left, right
        case Store(target, index, value):
            return target, index, value
        case Call(args=args):
            return args
        case _:
            assert_never(expr)
