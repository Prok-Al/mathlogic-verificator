from argparse import SUPPRESS, ArgumentParser
from statistics import median
from typing import TYPE_CHECKING

import z3

if TYPE_CHECKING or __package__:
    from ._check import _check, _header, _values
    from .spike_gcd import _axioms, _gcd, _ground_check
else:
    from _check import _check, _header, _values
    from spike_gcd import _axioms, _gcd, _ground_check

_n, _m, _x, _y = z3.Ints("n m x y")
_g = _gcd(z3.Abs(_n), _m)


def _inv(x: z3.ArithRef, y: z3.ArithRef, *, original: bool = False) -> z3.BoolRef:
    facts = z3.And(x >= 0, y >= 0, z3.Or(x > 0, y > 0), _gcd(x, y) == _g)
    return facts if original else z3.And(_m > 0, facts)


def _exit(
    *,
    original: bool = False,
    broken: bool = False,
    assertions: bool = False,
    coprime: bool = True,
) -> z3.BoolRef:
    """Build the loop exit VC by substituting the final integer divisions.

    Args:
        original: Omit the invariant that keeps the denominator positive.
        broken: Leave the denominator unchanged to model the faulty program.
        assertions: Require the intermediate facts before division as proof
            obligations, without assuming them.
        coprime: Require the reduced numerator and denominator to be coprime.

    Returns:
        Implication from the invariant and loop exit guard to the substituted
        postcondition, including any requested assertions.
    """
    rn = _n / _x
    rm = _m if broken else _m / _x
    post = z3.And(rm > 0, rn * _g == _n, rm * _g == _m)
    if coprime:
        post = z3.And(post, _gcd(z3.Abs(rn), rm) == 1)
    if assertions:
        facts = z3.And(_x > 0, _x == _g, _n % _x == 0, _m % _x == 0)
        post = z3.And(facts, post)
    return z3.Implies(z3.And(_inv(_x, _y, original=original), _y == 0), post)


def _compare_encodings(axioms: list[z3.QuantifierRef]) -> None:
    entry = z3.Implies(_m > 0, _inv(z3.Abs(_n), _m))
    active = z3.And(_inv(_x, _y), _y != 0)
    preserve = z3.Implies(active, _inv(_y, _x % _y))
    _check("simplify / вход", entry)
    _check("simplify / сохранение инварианта / A2", preserve, [axioms[1]])
    variables = (_n, _m, _x, _y)
    describe = _values(*variables)
    invalid = z3.And(_n == 2, _m == 0, _x == 2, _y == 0)
    _ground_check("Черновик без m > 0 / 2/0", z3.Implies(invalid, _exit(original=True)), variables)
    _ground_check("Локальные правила / выход", _exit(), variables)
    _ground_check("Локальные правила / ошибка знаменателя", _exit(broken=True), variables)

    basic = [axioms[i - 1] for i in (1, 2, 4, 6)]
    for label, claim, rules in [
        ("A1–A6", _exit(), axioms[:6]),
        ("A1, A2, A4, A6", _exit(), basic),
        ("С промежуточными утверждениями", _exit(assertions=True), basic),
        ("С A7", _exit(), [*basic, axioms[6]]),
        ("Без взаимной простоты", _exit(coprime=False), basic),
        ("Сломанный знаменатель", _exit(broken=True), basic),
    ]:
        _check(f"simplify / выход / {label}", claim, rules, describe=describe)


def _main() -> None:
    parser = ArgumentParser(
        description="Проверка сокращения дроби. Запуск с повторами — %(prog)s --repeat N.",
        usage=SUPPRESS,
        add_help=False,
        allow_abbrev=False,
    )
    options = parser.add_argument_group("Параметры")
    options.add_argument("-h", "--help", action="help", help="Показать эту справку.")
    options.add_argument(
        "--repeat",
        nargs="?",
        const="",
        metavar="N",
        help="Повторить три проверки выхода с локальными A6 и A7 по N раз.",
    )
    args, extra = parser.parse_known_args()
    if extra:
        parser.exit(2, "Неизвестные параметры. Для справки укажите --help.\n")
    try:
        repeats = 1 if args.repeat is None else int(args.repeat)
    except ValueError:
        parser.exit(2, "Укажите целое число повторов после --repeat.\n")
    if repeats < 1:
        parser.exit(2, "Число повторов должно быть положительным.\n")

    _header()
    axioms = _axioms()
    variables = (_n, _m, _x, _y)
    a6, a7 = (z3.substitute_vars(rule.body(), _m, z3.Abs(_n)) for rule in axioms[5:7])
    if args.repeat is None:
        _compare_encodings(axioms)
        _ground_check(
            "Локальная A6 без взаимной простоты", _exit(coprime=False), variables, instances=(a6,)
        )

    witness = z3.And(_n == 12, _m == 18, _x == 6, _y == 0)
    broken = _exit(broken=True)
    cases = (
        ("Локальные A6, A7 / выход", _exit(), "unsat"),
        ("Локальные A6, A7 / ошибка знаменателя", broken, "sat"),
        ("simplify_broken / 12/18", z3.Implies(witness, broken), "sat"),
    )
    summaries = []
    failed = False
    for label, claim, expected in cases:
        results = [
            _ground_check(label, claim, variables, instances=(a6, a7)) for _ in range(repeats)
        ]
        times = [result.elapsed_ms for result in results]
        matches = sum(result.status == expected for result in results)
        unknown = sum(result.status == "unknown" for result in results)
        states = {result.detail for result in results if result.status == "sat"}
        failed |= matches != repeats
        summaries.append(
            f"| {label} | {expected} | {matches}/{repeats} | {unknown} | "
            f"{median(times):.2f} | {max(times):.2f} | {len(states)} |"
        )
    if args.repeat is not None:
        print(
            "\n| Проверка | Ожидается | Совпадений | unknown | Медиана, мс | Максимум, мс | "
            "Разных состояний |"
        )
        print("|---|---|---:|---:|---:|---:|---:|")
        print(*summaries, sep="\n")
    if failed:
        raise SystemExit("Получены неожиданные ответы Z3. См. таблицу проверок.")


if __name__ == "__main__":
    _main()
