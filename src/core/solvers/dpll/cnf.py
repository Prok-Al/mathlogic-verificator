from typing import assert_never

from core.solvers.dpll.models import Clause, Cnf, PAnd, PConst, PNot, POr, Proposition, PVar


def _postorder(formula: Proposition) -> list[Proposition]:
    """Visit shared operands of expanded equivalences just once, before their parents."""
    order: list[Proposition] = []
    seen: set[int] = set()
    pending = [(formula, False)]

    while pending:
        node, ready = pending.pop()
        key = id(node)
        if key in seen:
            continue
        if ready:
            seen.add(key)
            order.append(node)
            continue

        pending.append((node, True))
        match node:
            case PVar() | PConst():
                pass
            case PNot(operand):
                pending.append((operand, False))
            case PAnd(left, right) | POr(left, right):
                pending.extend(((right, False), (left, False)))
            case _:
                assert_never(node)
    return order


def to_cnf(formula: Proposition) -> Cnf:
    """Encode the formula with Tseitin equivalences and assert its root literal.

    Args:
        formula: Formula with positive, one-based variable numbers.

    Returns:
        An equisatisfiable CNF preserving the input variable numbers.
    """
    nodes = _postorder(formula)
    num_vars = max((node.number for node in nodes if isinstance(node, PVar)), default=0)
    literals: dict[int, int] = {}
    clauses: list[Clause] = []

    for node in nodes:
        match node:
            case PVar(number):
                literals[id(node)] = number
            case PNot(operand):
                literals[id(node)] = -literals[id(operand)]
            case PConst(value):
                num_vars += 1
                literals[id(node)] = num_vars
                clauses.append((num_vars if value else -num_vars,))
            case PAnd(left, right) | POr(left, right):
                num_vars += 1
                literals[id(node)] = num_vars
                a, b, t = literals[id(left)], literals[id(right)], num_vars
                if isinstance(node, PAnd):
                    clauses.extend([(-t, a), (-t, b), (t, -a, -b)])
                else:
                    clauses.extend([(t, -a), (t, -b), (-t, a, b)])
            case _:
                assert_never(node)

    clauses.append((literals[id(formula)],))
    return Cnf(clauses, num_vars)
