from typing import TYPE_CHECKING

import z3

if TYPE_CHECKING or __package__:
    from ._check import _check, _header, _values
else:
    from _check import _check, _header, _values


def _main() -> None:
    _header()
    n, x, a, b = z3.Ints("n x a b")
    _check("countdown / вход", z3.Implies(n > 0, n >= 0))
    _check("countdown / сохранение инварианта", z3.Implies(z3.And(x >= 0, x > 0), x - 1 >= 0))
    _check("countdown / выход", z3.Implies(z3.And(x >= 0, x <= 0), x == 0))

    magnitude = z3.If(n < 0, -n, n)
    _check("abs / вход", z3.And(magnitude >= 0, z3.Or(magnitude == n, magnitude == -n)))

    for name, result in [("max", z3.If(a >= b, a, b)), ("max_broken", a)]:
        post = z3.And(result >= a, result >= b, z3.Or(result == a, result == b))
        _check(f"{name} / вход", post, describe=_values(a, b))

    exact = z3.ToReal(a + b) / 2
    truncated = z3.ToReal((a + b) / 2)
    _check("average / вход", 2 * exact == a + b)
    _check("average_broken / вход", 2 * truncated == a + b, describe=_values(a, b))


if __name__ == "__main__":
    _main()
