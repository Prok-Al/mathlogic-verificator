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
from core.wp.substitution import ExpressionIndex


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


def _logical_operands(expr: Expr, env: dict[str, Type]) -> tuple[Expr, ...]:
    match expr:
        case UnaryOp(UnaryOperator.NOT, operand):
            return (operand,)
        case BinaryOp(Op.AND | Op.OR | Op.IMPLIES | Op.IFF, left, right):
            return left, right
        case BinaryOp(Op.EQ | Op.NE, left, right) if _is_boolean(left, env) and _is_boolean(
            right, env
        ):
            return left, right
        case (
            BoolLit()
            | Var()
            | IntLit()
            | UnaryOp()
            | BinaryOp()
            | Quantified()
            | Index()
            | Call()
            | Store()
        ):
            return ()
        case _:
            assert_never(expr)


def _binary(op: Op, left: Proposition, right: Proposition) -> Proposition:
    match op:
        case Op.AND:
            return PAnd(left, right)
        case Op.OR:
            return POr(left, right)
        case Op.IMPLIES:
            return POr(PNot(left), right)
        case Op.IFF | Op.EQ | Op.NE:
            equivalent = PAnd(POr(PNot(left), right), POr(PNot(right), left))
            return PNot(equivalent) if op is Op.NE else equivalent
        case _:
            raise AssertionError(op)


def abstract(expr: Expr, env: dict[str, Type]) -> Abstraction:
    """Replace equal opaque subterms by the same atom, ignoring source spans.

    Compare opaque subterms structurally without interpreting arithmetic.

    Args:
        expr: Boolean expression to translate.
        env: Types of the program variables.

    Returns:
        A formula, the original variable numbers and whether no atoms were needed.
    """
    variables: dict[str, int] = {}
    atoms: dict[int, int] = {}
    expressions = ExpressionIndex()
    translated: dict[int, Proposition] = {}
    pending = [(expr, False)]

    while pending:
        node, ready = pending.pop()
        key = id(node)
        if key in translated:
            continue
        if not ready:
            operands = _logical_operands(node, env)
            if operands:
                pending.append((node, True))
                pending.extend((operand, False) for operand in reversed(operands))
                continue

        match node:
            case BoolLit(value):
                proposition: Proposition = PConst(value)
            case Var(name) if env.get(name) is Type.BOOL:
                proposition = PVar(variables.setdefault(name, len(variables) + len(atoms) + 1))
            case UnaryOp(UnaryOperator.NOT, operand):
                proposition = PNot(translated[id(operand)])
            case BinaryOp(op, left, right) if ready:
                proposition = _binary(op, translated[id(left)], translated[id(right)])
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
                atom = expressions.key(node)
                proposition = PVar(atoms.setdefault(atom, len(variables) + len(atoms) + 1))
            case _:
                assert_never(node)
        translated[key] = proposition

    return Abstraction(translated[id(expr)], variables, exact=not atoms)
