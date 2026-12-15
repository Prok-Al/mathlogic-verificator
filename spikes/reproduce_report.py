import os
import subprocess
import sys
from dataclasses import replace
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from typing import assert_never
from zipfile import ZipFile

import z3

from core.lang.builders import conjoin, implies, negate
from core.lang.models import (
    Assert,
    Assign,
    Assume,
    BinaryOp,
    BoolLit,
    Call,
    Command,
    Expr,
    Function,
    If,
    Index,
    IndexAssign,
    IntLit,
    Quantified,
    Seq,
    Skip,
    Store,
    UnaryOp,
    Var,
    While,
)
from core.library.repository import ProgramRepository
from core.parser.service import ParserService
from core.solvers.models import Failed, Proved, Unknown
from core.solvers.z3.service import Z3Solver
from core.vc.models import VcKind, VerificationCondition

_ROOT = Path(__file__).resolve().parents[1]
_REVISION = "b6a5ed0405a58c617aa22e968f1f0931e41d579b"
_LEMMAS = """
function lemmas(n: int, m: int) returns (r: int)
  requires m > 0 ==> (
    abs(n) % gcd(abs(n), m) == 0 && m % gcd(abs(n), m) == 0 &&
    gcd(abs(n) div gcd(abs(n), m), m div gcd(abs(n), m)) == 1)
{ skip; }
"""


def _substitute(expr: Expr, name: str, value: Expr) -> Expr:
    """Substitute one assignment in the examples with disjoint quantifier names."""

    def sub(child: Expr) -> Expr:
        return _substitute(child, name, value)

    match expr:
        case Var(key):
            return value if key == name else expr
        case IntLit() | BoolLit():
            return expr
        case UnaryOp(op, arg):
            return UnaryOp(op, sub(arg))
        case BinaryOp(op, left, right):
            return BinaryOp(op, sub(left), sub(right))
        case Call(func, args):
            return Call(func, tuple(map(sub, args)))
        case Quantified(q, var, typ, body):
            return expr if var == name else Quantified(q, var, typ, sub(body))
        case Index(target, index):
            return Index(sub(target), sub(index))
        case Store(target, index, item):
            return Store(sub(target), sub(index), sub(item))
        case _:
            assert_never(expr)


def _conditions(fn: Function) -> list[VerificationCondition]:
    """Build the entry and loop obligations for the report using LANGUAGE section 6.5.

    Args:
        fn: One parsed example with at most one loop.

    Returns:
        Entry first, then preservation and exit without the function precondition.
    """
    loops: list[VerificationCondition] = []

    def wp(cmd: Command, post: Expr) -> Expr:
        match cmd:
            case Seq(commands):
                for part in reversed(commands):
                    post = wp(part, post)
                return post
            case Assign(target, value):
                return _substitute(post, target, value)
            case IndexAssign(target, index, value):
                return _substitute(post, target, Store(Var(target), index, value))
            case If(guard, yes, no):
                return conjoin(
                    [implies(guard, wp(yes, post)), implies(negate(guard), wp(no, post))]
                )
            case While(guard, invariants, _, body):
                if cmd.span is None:
                    raise ValueError("Не указан номер строки цикла.")
                prefix = f"{fn.name}/loop@{cmd.span.line}/"
                inv = conjoin(invariants)
                keep = implies(conjoin([inv, guard]), wp(body, inv))
                leave = implies(conjoin([inv, negate(guard)]), post)
                loops.extend(
                    [
                        VerificationCondition(
                            prefix + "preserve",
                            fn.name,
                            VcKind.LOOP_PRESERVE,
                            keep,
                            cmd.span,
                            "Сохранение инварианта",
                        ),
                        VerificationCondition(
                            prefix + "exit",
                            fn.name,
                            VcKind.LOOP_EXIT,
                            leave,
                            cmd.span,
                            "Выход из цикла",
                        ),
                    ]
                )
                return inv
            case Skip() | Assert() | Assume():
                raise ValueError("Команда вне набора примеров отчёта.")
            case _:
                assert_never(cmd)

    formula = implies(conjoin(fn.requires), wp(fn.body, conjoin(fn.ensures)))
    entry = VerificationCondition(
        fn.name + "/entry", fn.name, VcKind.ENTRY, formula, fn.span, "Вход"
    )
    return [entry, *loops]


def _measure(fn: Function, lemmas: Expr | None) -> tuple[str, tuple[str, ...], float, list[str]]:
    """Measure all conditions, adding the local gcd facts only to the simplify exit."""
    started = perf_counter()
    solver = Z3Solver(timeout_ms=5000, poly_max_len=16)
    failed = []
    unknown = []
    for vc in _conditions(fn):
        if lemmas is not None and fn.name == "simplify" and vc.kind == VcKind.LOOP_EXIT:
            vc = replace(vc, formula=implies(lemmas, vc.formula))
        match solver.check(vc, fn.env()):
            case Failed():
                failed.append(vc.id)
            case Unknown(reason):
                if reason == "timeout":
                    reason = "Истекло время проверки"
                unknown.append(f"{vc.id} — {reason}")
            case Proved():
                pass
            case other:
                assert_never(other)
    verdict = "failed" if failed else "unknown" if unknown else "proved"
    return verdict, tuple(failed), (perf_counter() - started) * 1000, unknown


def _report() -> None:
    parser = ParserService()
    lemmas = parser.parse(_LEMMAS).functions[0].requires[0]
    items = [
        item
        for item in ProgramRepository(_ROOT / "examples").list_all()
        if item.file.split("/")[0] in {"gcd", "warmup", "derivative", "simplify"}
    ]
    if (
        len(items) != 14
        or len({item.file for item in items}) != 14
        or len({item.id for item in items}) != 14
    ):
        raise SystemExit("Для отчёта нужны 14 разных программ из каталога.")
    matches = [0, 0]
    differences = []
    print(f"Версия {_REVISION[:7]}, Python {sys.version.split()[0]}, Z3 {z3.get_version_string()}")
    print("| Программа | Исходный адаптер | Время, мс | Эксперимент | Время, мс |")
    print("|---|---|---:|---|---:|")
    for item in items:
        (fn,) = parser.parse(item.source).functions
        row = f"| [{Path(item.file).stem}]({item.file}) |"
        for index, facts in enumerate((None, lemmas)):
            verdict, failing, elapsed, unknown = _measure(fn, facts)
            row += f" {verdict} | {elapsed:.2f} |".replace(".", ",")
            if verdict == item.expected.value and failing == item.failing:
                matches[index] += 1
            else:
                mode = "С A6 и A7" if index else "Исходный адаптер"
                details = ", ".join([*failing, *unknown]) or "все условия доказаны"
                differences.append(f"{mode}, {item.id} — {verdict}. {details}")
        print(row)
    print("", *differences, sep="\n")
    print(f"Совпадений с каталогом без лемм {matches[0]}/14, с A6 и A7 {matches[1]}/14.")
    if matches[1] != len(items):
        raise SystemExit("Эксперимент не подтвердил все ожидания каталога.")


def _run_snapshot() -> int:
    """Run the pinned parser and adapter in a child process without switching branches."""
    snapshot = subprocess.run(
        ["git", "archive", "--format=zip", _REVISION, "src/core"],
        cwd=_ROOT,
        capture_output=True,
        check=False,
    )
    if snapshot.returncode:
        raise SystemExit(
            f"Не удалось прочитать локальный снимок Git {_REVISION[:7]}. "
            f"Проверьте его наличие командой git cat-file -t {_REVISION}."
        )
    with TemporaryDirectory() as folder:
        with ZipFile(BytesIO(snapshot.stdout)) as archive:
            archive.extractall(folder)
        return subprocess.call(
            [sys.executable, str(Path(__file__).resolve()), "--measure"],
            env={**os.environ, "PYTHONPATH": str(Path(folder) / "src")},
        )


if __name__ == "__main__":
    if sys.argv[1:] == ["--measure"]:
        _report()
    else:
        raise SystemExit(_run_snapshot())
