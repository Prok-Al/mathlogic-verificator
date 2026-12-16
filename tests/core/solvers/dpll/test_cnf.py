from itertools import product
from random import Random
from typing import assert_never

import pytest

from core.lang.builders import negate
from core.lang.models import BinaryOp, BinaryOperator, Expr, Type, Var
from core.solvers.dpll.abstraction import abstract
from core.solvers.dpll.cnf import to_cnf
from core.solvers.dpll.dpll import solve
from core.solvers.dpll.models import PAnd, PConst, PNot, POr, Proposition, PVar


def _generate(rng: Random, count: int, depth: int) -> Proposition:
    if depth == 0 or rng.random() < 0.2:
        if rng.random() < 0.2:
            return PConst(rng.choice((True, False)))
        return PVar(rng.randint(1, count))
    left = _generate(rng, count, depth - 1)
    if rng.random() < 0.3:
        return PNot(left)
    right = _generate(rng, count, depth - 1)
    return rng.choice((PAnd, POr))(left, right)


def _evaluate(formula: Proposition, model: dict[int, bool]) -> bool:
    match formula:
        case PVar(number):
            return model[number]
        case PConst(value):
            return value
        case PNot(operand):
            return not _evaluate(operand, model)
        case PAnd(left, right):
            return _evaluate(left, model) and _evaluate(right, model)
        case POr(left, right):
            return _evaluate(left, model) or _evaluate(right, model)
        case _:
            assert_never(formula)


@pytest.mark.parametrize("seed", range(200))
def test_tseitin_matches_truth_table(seed: int) -> None:
    count = 1 + seed % 8
    formula = _generate(Random(seed), count, 5)
    satisfiable = any(
        _evaluate(formula, dict(enumerate(row, start=1)))
        for row in product((False, True), repeat=count)
    )
    cnf = to_cnf(formula)
    model = solve(cnf)
    assert (model is not None) == satisfiable
    if model is not None:
        assert _evaluate(formula, model)
        for clause in cnf.clauses:
            assert any(model[abs(literal)] == (literal > 0) for literal in clause)


def test_tseitin_keeps_shared_subformulas_linear() -> None:
    formula: Proposition = PVar(1)
    for _ in range(30):
        formula = POr(formula, PNot(formula))
    cnf = to_cnf(formula)
    assert cnf.num_vars == 31
    assert len(cnf.clauses) == 91


def test_tseitin_keeps_shared_ast_equivalences_linear() -> None:
    levels = 12
    formula: Expr = Var("a")
    for _ in range(levels):
        formula = BinaryOp(BinaryOperator.IFF, formula, formula)
    cnf = to_cnf(abstract(negate(formula), {"a": Type.BOOL}).formula)
    assert len(cnf.clauses) <= 9 * levels + 1


@pytest.mark.parametrize("count", [400, 1200])
def test_deep_ast_equivalences_convert_to_cnf_without_recursion(count: int) -> None:
    atom = Var("a")
    formula: Expr = atom
    for _ in range(count - 1):
        formula = BinaryOp(BinaryOperator.IFF, formula, atom)
    cnf = to_cnf(abstract(negate(formula), {"a": Type.BOOL}).formula)
    assert len(cnf.clauses) <= 9 * (count - 1) + 1
