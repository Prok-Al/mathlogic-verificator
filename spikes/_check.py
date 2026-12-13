from collections.abc import Callable, Iterable
from time import perf_counter
from typing import NamedTuple

import z3

TIMEOUT_MS = 5000
MAX_REFINEMENTS = 64


class _Result(NamedTuple):
    status: str
    elapsed_ms: float
    detail: str


def _header() -> None:
    print(f"Z3 {z3.get_version_string()}, лимит {TIMEOUT_MS} мс на условие\n")
    print("| Условие | Ответ на отрицание | Время, мс | Модель или причина |")
    print("|---|---|---:|---|")


def _check(
    name: str,
    formula: z3.BoolRef,
    assumptions: Iterable[z3.BoolRef] = (),
    *,
    describe: Callable[[z3.ModelRef], str] | None = None,
    refine: Callable[[z3.ModelRef], list[z3.BoolRef]] | None = None,
    search_hint: z3.BoolRef | None = None,
) -> _Result:
    """Check a VC in isolation and print a Markdown row.

    Args:
        name: Experiment and condition label.
        formula: Validity claim with free program variables.
        assumptions: Axioms or domain restrictions for this condition.
        describe: Optional rendering of a counterexample.
        refine: Optional sound facts excluding a spurious model.
        search_hint: Temporary assumption to try after a spurious model.
            Only an unrestricted check can establish validity.

    Returns:
        Solver status, elapsed milliseconds and rendered details.
    """
    solver = z3.Solver()
    solver.add(*assumptions, z3.Not(formula))
    started = perf_counter()
    status, detail = "unknown", "Лимит уточнений модели"
    hint = None
    refinements = 0
    while True:
        remaining = TIMEOUT_MS - int(1000 * (perf_counter() - started))
        if remaining <= 0:
            detail = "Таймаут"
            break
        solver.set(timeout=remaining)
        result = solver.check() if hint is None else solver.check(hint)
        if hint is not None and result != z3.sat:
            hint = None
            continue
        if result == z3.unknown:
            reason = solver.reason_unknown()
            detail = {
                "timeout": "Истекло время проверки",
                "canceled": "Проверка прервана",
                "unknown": "Решатель не указал причину",
            }.get(reason, f"Диагностика Z3 — {reason}")
            break
        if result == z3.unsat:
            status, detail = "unsat", "—"
            break
        model = solver.model()
        if refine and (facts := refine(model)):
            if refinements == MAX_REFINEMENTS:
                break
            solver.add(*facts)
            refinements += 1
            if refinements == 1:
                hint = search_hint
            continue
        status = "sat"
        detail = describe(model) if describe else str(model)
        break
    elapsed = (perf_counter() - started) * 1000
    detail = " ".join(detail.split()).replace("|", "&#124;")
    print(f"| {name} | {status} | {elapsed:.2f} | {detail} |", flush=True)
    return _Result(status, elapsed, detail)


def _values(*terms: z3.ExprRef) -> Callable[[z3.ModelRef], str]:
    def render(model: z3.ModelRef) -> str:
        return ", ".join(f"{t}={model.eval(t, model_completion=True)}" for t in terms)

    return render
