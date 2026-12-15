from itertools import combinations

from core.solvers.dpll.dpll import solve
from core.solvers.dpll.models import Clause, Cnf


def test_empty_cnf_is_satisfiable() -> None:
    assert solve(Cnf([], 0)) == {}


def test_empty_clause_is_unsatisfiable() -> None:
    assert solve(Cnf([()], 0)) is None


def test_conflicting_units_are_unsatisfiable() -> None:
    assert solve(Cnf([(1,), (-1,)], 1)) is None


def test_three_pigeons_cannot_fit_in_two_holes() -> None:
    pigeons: list[Clause] = [(1, 2), (3, 4), (5, 6)]
    exclusions: list[Clause] = [
        (-first[hole], -second[hole])
        for first, second in combinations(pigeons, 2)
        for hole in range(2)
    ]
    assert solve(Cnf(pigeons + exclusions, 6)) is None


def test_search_can_backtrack_without_mutating_the_input() -> None:
    clauses: list[Clause] = [(1, 2), (-1, 2), (-1, -2)]
    cnf = Cnf(clauses.copy(), 2)
    assert solve(cnf) == {1: False, 2: True}
    assert cnf.clauses == clauses


def test_pure_literal_satisfies_both_clauses() -> None:
    model = solve(Cnf([(1, -2), (-1, -2)], 2))
    assert model is not None
    assert model[2] is False


def test_long_unit_chain_does_not_use_the_python_call_stack() -> None:
    size = 1200
    clauses = [(1,), *((-i, i + 1) for i in range(1, size))]
    assert solve(Cnf(clauses, size)) == dict.fromkeys(range(1, size + 1), True)
