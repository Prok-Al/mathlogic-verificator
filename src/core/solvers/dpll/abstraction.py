from typing import assert_never

from core.lang.models import (
    COMPARISON_OPERATORS,
    LOGICAL_OPERATORS,
    BinaryOp,
    BoolLit,
    Call,
    Expr,
    Index,
    IntLit,
    Quantified,
    Store,
    Type,
    UnaryOp,
    UnaryOperator,
    Var,
)
from core.lang.models import BinaryOperator as Op
from core.solvers.dpll.models import Abstraction, PAnd, PConst, PNot, POr, Proposition, PVar
from core.typecheck.service import infer_type


def _is_boolean(expr: Expr, env: dict[str, Type]) -> bool:
    try:
        return infer_type(expr, env) is Type.BOOL
    except NotImplementedError:
        match expr:
            case BoolLit() | Quantified():
                return True
            case Var(name):
                return env.get(name) is Type.BOOL
            case UnaryOp(op):
                return op is UnaryOperator.NOT
            case BinaryOp(op):
                return op in LOGICAL_OPERATORS or op in COMPARISON_OPERATORS
            case IntLit() | Call() | Index() | Store():
                return False
            case _:
                assert_never(expr)


def abstract(expr: Expr, env: dict[str, Type]) -> Abstraction:
    """Replace equal opaque subterms by the same atom, ignoring source spans.

    Args:
        expr: Boolean expression to translate.
        env: Types of the program variables.

    Returns:
        A formula, the original variable numbers and whether no atoms were needed.
    """
    variables: dict[str, int] = {}
    atoms: dict[Expr, int] = {}

    def visit(node: Expr) -> Proposition:
        match node:
            case BoolLit(value):
                return PConst(value)
            case Var(name) if env.get(name) is Type.BOOL:
                return PVar(variables.setdefault(name, len(variables) + len(atoms) + 1))
            case UnaryOp(UnaryOperator.NOT, operand):
                return PNot(visit(operand))
            case BinaryOp(Op.AND, left, right):
                return PAnd(visit(left), visit(right))
            case BinaryOp(Op.OR, left, right):
                return POr(visit(left), visit(right))
            case BinaryOp(Op.IMPLIES, left, right):
                return POr(PNot(visit(left)), visit(right))
            case BinaryOp(op, left, right) if op is Op.IFF or (
                op in (Op.EQ, Op.NE) and _is_boolean(left, env) and _is_boolean(right, env)
            ):
                a, b = visit(left), visit(right)
                equivalent = PAnd(POr(PNot(a), b), POr(PNot(b), a))
                return PNot(equivalent) if op is Op.NE else equivalent
            case (
                Var()
                | IntLit()
                | UnaryOp()
                | BinaryOp()
                | Quantified()
                | Index()
                | Call()
                | Store()
            ):
                return PVar(atoms.setdefault(node, len(variables) + len(atoms) + 1))
            case _:
                assert_never(node)

    formula = visit(expr)
    return Abstraction(formula, variables, exact=not atoms)
