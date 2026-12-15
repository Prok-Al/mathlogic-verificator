from typing import TYPE_CHECKING

import z3

if TYPE_CHECKING or __package__:
    from ._check import _check, _header
else:
    from _check import _check, _header

_int = z3.IntSort()
_p = z3.Array("p", _int, _int)
_d = z3.Array("d", _int, _int)
_pl, _dl, _i = z3.Ints("pl dl i")


def _prefix(coefficients: z3.ArrayRef, end: z3.ArithRef) -> z3.BoolRef:
    k = z3.Int("k")
    correct = coefficients[k] == (k + 1) * _p[k + 1]
    return z3.ForAll([k], z3.Implies(z3.And(k >= 0, k < end), correct))


def _inv(coefficients: z3.ArrayRef, length: z3.ArithRef, i: z3.ArithRef) -> z3.BoolRef:
    return z3.And(i >= 0, i <= length, length == _pl - 1, _prefix(coefficients, i))


def _describe(model: z3.ModelRef) -> str:
    length = model.eval(_pl, model_completion=True).as_long()
    i = model.eval(_i, model_completion=True).as_long()
    coeffs = [model.eval(_p[k], model_completion=True) for k in range(min(length, 16))]
    factor = model.eval(_p[i + 1], model_completion=True).as_long()
    suffix = " (первые 16)" if length > 16 else ""
    return f"p={coeffs}{suffix}, i={i}, записано {i * factor}, нужно {(i + 1) * factor}"


def _main() -> None:
    _header()
    length = z3.If(_pl - 1 > 0, _pl - 1, 0)
    initial = _inv(z3.K(_int, 0), length, z3.IntVal(0))
    _check("derivative / вход", z3.Implies(_pl >= 1, initial))
    _check("Константа", z3.Implies(_pl == 1, z3.And(initial, length == 0)))

    active = z3.And(_inv(_d, _dl, _i), _i < _dl)
    domain = [_pl >= 0, _dl >= 0]
    updated = z3.Store(_d, _i, (_i + 1) * _p[_i + 1])
    _check(
        "derivative / сохранение инварианта", z3.Implies(active, _inv(updated, _dl, _i + 1)), domain
    )

    stopped = z3.And(_inv(_d, _dl, _i), _i >= _dl)
    post = z3.And(_dl == _pl - 1, _prefix(_d, _dl))
    _check("derivative / выход", z3.Implies(stopped, post), domain)

    broken = z3.Store(_d, _i, _i * _p[_i + 1])
    claim = z3.Implies(active, _inv(broken, _dl, _i + 1))
    _check("derivative_broken / сохранение инварианта", claim, domain, describe=_describe)
    witness = [_pl == 2, _p[0] == 0, _p[1] == 1, _i == 0, _d == z3.K(_int, 0)]
    _check("derivative_broken / p=[0, 1]", claim, domain + witness, describe=_describe)


if __name__ == "__main__":
    _main()
