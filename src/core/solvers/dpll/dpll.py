from core.solvers.dpll.models import Clause, Cnf


def _simplify(clauses: list[Clause], literal: int) -> list[Clause]:
    return [
        tuple(item for item in clause if item != -literal) if -literal in clause else clause
        for clause in clauses
        if literal not in clause
    ]


def _forced_or_pure(clauses: list[Clause]) -> int | None:
    for clause in clauses:
        if len(clause) == 1:
            return clause[0]
    literals = {item for clause in clauses for item in clause}
    return next((item for item in literals if -item not in literals), None)


def solve(cnf: Cnf) -> dict[int, bool] | None:
    """Search iteratively, saving the opposite branch only for a genuine choice.

    Args:
        cnf: Clauses with signed, one-based literals.

    Returns:
        A satisfying assignment, filling unconstrained variables with false,
        or None if every branch leads to an empty clause.
    """
    stack: list[tuple[list[Clause], dict[int, bool]]] = [(cnf.clauses, {})]
    while stack:
        clauses, model = stack.pop()
        if not clauses:
            return {i: model.get(i, False) for i in range(1, cnf.num_vars + 1)}
        if () in clauses:
            continue

        literal = _forced_or_pure(clauses)
        if literal is None:
            literal = min(clauses, key=len)[0]
            alternative = model | {abs(literal): literal < 0}
            stack.append((_simplify(clauses, -literal), alternative))

        model[abs(literal)] = literal > 0
        stack.append((_simplify(clauses, literal), model))
    return None
