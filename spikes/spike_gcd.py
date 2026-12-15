from math import gcd
from typing import TYPE_CHECKING

import z3

if TYPE_CHECKING or __package__:
    from ._check import _check, _header, _Result, _values
else:
    from _check import _check, _header, _Result, _values

_gcd = z3.Function("gcd", z3.IntSort(), z3.IntSort(), z3.IntSort())
_SMALL_VALUE_LIMIT = 3
_LABELS = {
    "entry": "вход",
    "preserve": "сохранение инварианта",
    "exit": "выход",
    "broken/entry": "вход со слабым предусловием",
    "weak/exit": "выход со слабым инвариантом",
}


def _axioms() -> list[z3.QuantifierRef]:
    u, v = z3.Ints("u v")
    g = _gcd(u, v)
    positive = z3.And(u >= 0, v >= 0, z3.Or(u > 0, v > 0))

    def rule(guard: z3.BoolRef, conclusion: z3.BoolRef) -> z3.QuantifierRef:
        return z3.ForAll([u, v], z3.Implies(guard, conclusion), patterns=[g])

    return [
        z3.ForAll([u], z3.Implies(u > 0, _gcd(u, 0) == u), patterns=[_gcd(u, 0)]),
        rule(z3.And(u >= 0, v > 0), g == _gcd(v, u % v)),
        rule(z3.And(u >= 0, v >= 0), g == _gcd(v, u)),
        rule(positive, g > 0),
        rule(z3.And(u >= v, v > 0), g == _gcd(u - v, v)),
        rule(positive, z3.And(u % g == 0, v % g == 0)),
        rule(z3.And(u >= 0, v > 0), _gcd(u / g, v / g) == 1),
    ]


def _ground_check(
    name: str,
    formula: z3.BoolRef,
    variables: tuple[z3.ExprRef, ...],
    *,
    instances: tuple[z3.BoolRef, ...] = (),
) -> _Result:
    """Compare the adapter's local Euclidean rules on quantifier-free VCs.

    Validate each candidate against math.gcd. After the first mismatch,
    prefer a small state to avoid refining unrelated large argument pairs.

    Args:
        name: Experiment label.
        formula: Quantifier-free claim over integer expressions.
        variables: Integer terms to bound temporarily and display on failure.
        instances: Additional valid instances of the gcd axioms.

    Returns:
        Status, elapsed time and details after validating the gcd values.
    """
    calls: dict[z3.ExprRef, None] = {}
    pending = [formula]
    while pending:
        term = pending.pop()
        if term.decl() == _gcd:
            calls[term] = None
        pending.extend(term.children())

    rules = []
    for call in calls:
        u, v = call.children()
        rules.extend(
            [
                z3.Implies(z3.And(u >= 0, v == 0), call == u),
                z3.Implies(z3.And(u == 0, v >= 0), call == v),
                z3.Implies(z3.And(u >= 0, v > 0), call == _gcd(v, u % v)),
                z3.Implies(z3.And(u >= 0, v >= 0, z3.Or(u > 0, v > 0)), call > 0),
            ]
        )

    def refine(model: z3.ModelRef) -> list[z3.BoolRef]:
        facts = []
        for call in calls:
            u, v = (model.eval(t, model_completion=True).as_long() for t in call.children())
            actual = model.eval(call, model_completion=True).as_long()
            if actual != gcd(u, v):
                facts.append(_gcd(u, v) == gcd(u, v))
        return facts

    small_state = z3.And(*[z3.Abs(v) <= _SMALL_VALUE_LIMIT for v in variables])
    return _check(
        name,
        formula,
        [*rules, *instances],
        describe=_values(*variables),
        refine=refine,
        search_hint=small_state,
    )


def _conditions(*, normalize: bool = False) -> dict[str, z3.BoolRef]:
    a, b, x, y = z3.Ints("a b x y")

    def value(u: z3.ArithRef, v: z3.ArithRef) -> z3.ArithRef:
        return _gcd(z3.Abs(u), z3.Abs(v)) if normalize else _gcd(u, v)

    def valid(u: z3.ArithRef, v: z3.ArithRef) -> z3.BoolRef:
        return z3.And(u >= 0, v >= 0, z3.Or(u > 0, v > 0))

    def inv(u: z3.ArithRef, v: z3.ArithRef) -> z3.BoolRef:
        return z3.And(valid(u, v), value(u, v) == value(a, b))

    post = z3.And(x > 0, x == value(a, b))
    return {
        "entry": z3.Implies(valid(a, b), inv(a, b)),
        "preserve": z3.Implies(z3.And(inv(x, y), y != 0), inv(y, x % y)),
        "exit": z3.Implies(z3.And(inv(x, y), y == 0), post),
        "broken/entry": z3.Implies(z3.And(a >= 0, b >= 0), inv(a, b)),
        "weak/exit": z3.Implies(z3.And(valid(x, y), y == 0), post),
    }


def _divisor_checks() -> None:
    a, b, x, y, d = z3.Ints("a b x y d")
    common = z3.And(a % d == 0, b % d == 0)

    def inv(u: z3.ArithRef, v: z3.ArithRef) -> z3.BoolRef:
        same = common == z3.And(u % d == 0, v % d == 0)
        return z3.And(u >= 0, v >= 0, z3.Or(u > 0, v > 0), z3.ForAll([d], z3.Implies(d > 0, same)))

    pre = z3.And(a >= 0, b >= 0, z3.Or(a > 0, b > 0))
    post = z3.And(x > 0, z3.ForAll([d], z3.Implies(d > 0, common == (x % d == 0))))
    _check("Делители / вход", z3.Implies(pre, inv(a, b)))
    _check("Делители / сохранение инварианта", z3.Implies(z3.And(inv(x, y), y != 0), inv(y, x % y)))
    _check("Делители / выход", z3.Implies(z3.And(inv(x, y), y == 0), post))


def _main() -> None:
    _header()
    a, b, x, y = z3.Ints("a b x y")
    axioms = _axioms()
    conditions = _conditions()
    _check(
        "Без аксиом / вход со слабым предусловием",
        conditions["broken/entry"],
        describe=_values(a, b),
    )
    witness = z3.And(a == 6, b == 4, x == 1, y == 0)
    _ground_check(
        "Слабый инвариант / пример", z3.Implies(witness, conditions["weak/exit"]), (a, b, x, y)
    )
    for name in ("entry", "preserve", "exit"):
        formula = conditions[name]
        for label, rules in [("Без аксиом", []), ("A1", axioms[:1]), ("A2", axioms[1:2])]:
            _check(f"{label} / {_LABELS[name]}", formula, rules, describe=_values(a, b, x, y))
    for count in range(2, 7):
        for name, formula in conditions.items():
            terms = (a, b) if name.endswith("entry") else (a, b, x, y)
            _check(
                f"A1–A{count} / {_LABELS[name]}", formula, axioms[:count], describe=_values(*terms)
            )
    for name, formula in _conditions(normalize=True).items():
        terms = (a, b) if name.endswith("entry") else (a, b, x, y)
        _ground_check(f"Локальные правила / {_LABELS[name]}", formula, terms)
    _divisor_checks()


if __name__ == "__main__":
    _main()
