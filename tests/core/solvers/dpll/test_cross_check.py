from pathlib import Path
from random import Random
from typing import assert_never

import pytest
import z3

from core.lang.builders import FALSE, TRUE, conjoin, implies, negate
from core.lang.models import (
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
from core.lang.printer import to_text
from core.library.models import ExpectedVerdict
from core.library.repository import ProgramRepository
from core.solvers.dpll.service import DpllSolver
from core.solvers.models import Failed, Proved, Verdict
from core.vc.models import VcKind, VerificationCondition

EXAMPLES = Path(__file__).resolve().parents[4] / "examples"
OPERATORS = (Op.AND, Op.OR, Op.IMPLIES, Op.IFF, Op.EQ, Op.NE)


def _to_z3(expr: Expr) -> z3.BoolRef:
    match expr:
        case BoolLit(value):
            return z3.BoolVal(value)
        case Var(name):
            return z3.Bool(name)
        case UnaryOp(UnaryOperator.NOT, operand):
            return z3.Not(_to_z3(operand))
        case BinaryOp(op, left, right):
            a, b = _to_z3(left), _to_z3(right)
            if op is Op.AND:
                return z3.And(a, b)
            if op is Op.OR:
                return z3.Or(a, b)
            if op is Op.IMPLIES:
                return z3.Implies(a, b)
            if op in (Op.IFF, Op.EQ):
                return a == b
            if op is Op.NE:
                return a != b
            raise AssertionError(op)
        case IntLit() | UnaryOp() | Quantified() | Index() | Call() | Store():
            raise AssertionError(expr)
        case _:
            assert_never(expr)


def _compare(name: str, formula: Expr, names: tuple[str, ...]) -> Verdict:
    vc = VerificationCondition(f"{name}/entry", name, VcKind.ENTRY, formula, None, "")
    env = dict.fromkeys(names, Type.BOOL)
    verdict = DpllSolver().check(vc, env)
    solver = z3.Solver()
    solver.add(z3.Not(_to_z3(formula)))
    result = solver.check()
    if result == z3.unsat:
        assert verdict == Proved()
    else:
        assert result == z3.sat
        assert isinstance(verdict, Failed)
        assert verdict.model.keys() == env.keys()
        for key, value in verdict.model.items():
            assert isinstance(value, bool)
            solver.add(z3.Bool(key) == value)
        assert solver.check() == z3.sat
    return verdict


def _generate(rng: Random, names: tuple[str, ...], depth: int) -> Expr:
    if depth == 0 or rng.random() < 0.15:
        if rng.random() < 0.15:
            return rng.choice((TRUE, FALSE))
        return Var(rng.choice(names))
    left = _generate(rng, names, depth - 1)
    if rng.random() < 0.2:
        return negate(left)
    return BinaryOp(rng.choice(OPERATORS), left, _generate(rng, names, depth - 1))


@pytest.mark.parametrize("seed", range(200))
def test_random_boolean_vc_matches_z3(seed: int) -> None:
    names = tuple(f"x{i}" for i in range(1 + seed % 8))
    formula = _generate(Random(1000 + seed), names, 5)
    _compare("random", formula, names)


A, B, C, S = Var("a"), Var("b"), Var("c"), Var("s")
AB = BinaryOp(Op.AND, A, B)
MAJORITY = BinaryOp(Op.OR, BinaryOp(Op.OR, AB, BinaryOp(Op.AND, A, C)), BinaryOp(Op.AND, B, C))
MUX = BinaryOp(Op.OR, BinaryOp(Op.AND, S, A), BinaryOp(Op.AND, negate(S), B))
XOR = BinaryOp(Op.NE, A, B)


@pytest.mark.parametrize(
    ("name", "names", "spec", "guard", "then_value", "correct_else", "broken_else"),
    [
        ("xor", ("a", "b"), XOR, A, negate(B), B, negate(B)),
        ("mux", ("s", "a", "b"), MUX, S, A, B, A),
        (
            "majority",
            ("a", "b", "c"),
            MAJORITY,
            AB,
            TRUE,
            BinaryOp(Op.AND, C, BinaryOp(Op.OR, A, B)),
            BinaryOp(Op.AND, C, AB),
        ),
    ],
)
@pytest.mark.parametrize("broken", [False, True])
def test_example_vc_matches_z3(
    name: str,
    names: tuple[str, ...],
    spec: Expr,
    guard: Expr,
    then_value: Expr,
    correct_else: Expr,
    broken_else: Expr,
    broken: bool,
) -> None:
    """Bind the hand-built weakest precondition to the exact source of both branches."""
    example = ProgramRepository(EXAMPLES).get(name + ("-broken" if broken else ""))
    else_value = broken_else if broken else correct_else
    params = ", ".join(f"{key}: bool" for key in names)
    code = (
        f"function {name}({params}) returns (r: bool) "
        f"ensures r <==> {to_text(spec, unicode=False)} "
        f"{{ if ({to_text(guard, unicode=False)}) {{ r := {to_text(then_value, unicode=False)}; }} "
        f"else {{ r := {to_text(else_value, unicode=False)}; }} }}"
    )
    lines = (line.split("//")[0] for line in example.source.splitlines())
    assert " ".join(" ".join(lines).split()) == code

    then_post = BinaryOp(Op.IFF, then_value, spec)
    else_post = BinaryOp(Op.IFF, else_value, spec)
    wp = conjoin([implies(guard, then_post), implies(negate(guard), else_post)])
    verdict = _compare(name, implies(TRUE, wp), names)
    if broken:
        assert isinstance(verdict, Failed)
        assert example.expected is ExpectedVerdict.FAILED
        assert example.failing == (f"{name}/entry",)
    else:
        assert verdict == Proved()
        assert example.expected is ExpectedVerdict.PROVED
        assert not example.failing
