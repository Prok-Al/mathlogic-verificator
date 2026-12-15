from collections import Counter
from collections.abc import Iterator
from fractions import Fraction
from itertools import product
from math import gcd


def _euclid(x: int, y: int) -> int:
    while y:
        x, y = y, x % y
    return x


def _samples() -> Iterator[tuple[str, bool]]:
    """Compare Python equivalents of the examples against their specifications.

    Yields:
        Program name and whether the current input satisfies the checked property.
        A weak invariant is evaluated on reachable executions only.
    """
    signed = range(-20, 21)
    positive = range(1, 21)
    for n in positive:
        x = n
        while x > 0:
            x -= 1
        yield "countdown", x == 0
    for n in signed:
        yield "abs", (-n if n < 0 else n) == abs(n)
    for a, b in product(signed, repeat=2):
        yield "max", (a if a >= b else b) == max(a, b)
        yield "max_broken", a == max(a, b)
        yield "average", 2 * Fraction(a + b, 2) == a + b
        yield "average_broken", 2 * ((a + b) // 2) == a + b

    for a, b in product(range(21), repeat=2):
        result = _euclid(a, b)
        valid = result > 0 and result == gcd(a, b)
        yield "gcd_broken_precondition", valid
        if a or b:
            yield "gcd", valid
            yield "gcd_ru", valid
            yield "gcd_weak_invariant", valid

    for length in range(1, 6):
        for p in product(range(-2, 3), repeat=length):
            expected = [k * p[k] for k in range(1, length)]
            for name, shift in (("derivative", 1), ("derivative_broken", 0)):
                d = [0] * (length - 1)
                for i in range(len(d)):
                    d[i] = (i + shift) * p[i + 1]
                yield name, d == expected

    for n, m in product(signed, positive):
        x = _euclid(abs(n), m)
        reduced = Fraction(n, m)
        pair = (reduced.numerator, reduced.denominator)
        yield "simplify", (n // x, m // x) == pair
        yield "simplify_broken", (n // x, m) == pair


def _main() -> None:
    totals: Counter[str] = Counter()
    failures: Counter[str] = Counter()
    for name, valid in _samples():
        totals[name] += 1
        if not valid:
            failures[name] += 1
    print("| Программа | Входов | Нарушений |")
    print("|---|---:|---:|")
    for name, count in totals.items():
        print(f"| {name} | {count} | {failures[name]} |")
    print(f"| Всего | {totals.total()} | {failures.total()} |")
    if set(failures) != {name for name in totals if "_broken" in name}:
        raise SystemExit("Нарушения обнаружены не в тех программах, где ожидались.")


if __name__ == "__main__":
    _main()
