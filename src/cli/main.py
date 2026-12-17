import time
from pathlib import Path
from typing import Annotated, Never

import typer
from rich.table import Table
from rich.text import Text

from cli.output import assignments, console, located, show_function, summary
from core.lang.exceptions import VerificatorError
from core.library.models import ExampleProgram
from core.library.repository import ProgramRepository
from core.verifier.dependencies import create_container
from core.verifier.schemas import DiagnosticSchema, VerificationReport
from core.verifier.service import VerifierService, aggregate_status

app = typer.Typer(
    name="verificator",
    help="Верификатор программ на основе логики Хоара.",
    no_args_is_help=True,
)
SolverOption = Annotated[str, typer.Option("--solver", help="Решатель (z3 или dpll).")]
_SOURCE_ERROR = 3
_EXIT_CODES = {"proved": 0, "failed": 1, "unknown": 2}


def _error(message: str) -> Never:
    console.print(message, style="red")
    raise typer.Exit(_SOURCE_ERROR)


def _read(file: Path) -> str:
    try:
        return file.read_text(encoding="utf-8")
    except (OSError, UnicodeError) as error:
        _error(f"Не удалось прочитать файл {file} в UTF-8. {error}")


def _diagnostics(errors: list[DiagnosticSchema]) -> None:
    if errors:
        _error("\n".join(located(error.message, error.span) for error in errors))


def _arguments(args: list[str]) -> dict[str, str]:
    inputs: dict[str, str] = {}
    for arg in args:
        key, separator, value = arg.partition("=")
        key = key.strip()
        if not separator or not key or not value.strip():
            _error("Для --arg укажите имя и значение в формате имя=значение")
        if key in inputs:
            _error(f"Параметр '{key}' задан несколько раз")
        inputs[key] = value.strip()
    return inputs


def _verify(service: VerifierService, source: str, solver: str) -> VerificationReport:
    try:
        return service.verify(source, solver)
    except VerificatorError as error:
        _error(str(error))


@app.command(help="Проверить программу и вывести условия корректности.")
def verify(
    file: Path,
    solver: SolverOption = "z3",
    function: Annotated[str | None, typer.Option("--function", help="Имя функции.")] = None,
    show_smt: Annotated[bool, typer.Option("--show-smt", help="Показать запросы SMT-LIB.")] = False,
) -> None:
    source = _read(file)
    with create_container() as container:
        report = _verify(container.get(VerifierService), source, solver)
    _diagnostics(report.errors)
    selected = [f for f in report.functions if function is None or f.name == function]
    if not selected:
        _error(f"Функция '{function}' не найдена в программе")
    for result in selected:
        show_function(result, show_smt)
    status = aggregate_status(f.status for f in selected)
    console.print("Итог", summary(status, selected))
    raise typer.Exit(_EXIT_CODES[status])


@app.command(help="Выполнить функцию на заданных входных данных.")
def run(
    file: Path,
    function: Annotated[str, typer.Option("--function", help="Имя функции.")],
    arg: Annotated[
        list[str] | None, typer.Option("--arg", help="Параметр в формате имя=значение.")
    ] = None,
) -> None:
    source = _read(file)
    inputs = _arguments(arg or [])
    with create_container() as container:
        report = container.get(VerifierService).run(source, function, inputs)
    _diagnostics(report.errors)
    if report.stop_reason:
        console.print(report.stop_reason, style="yellow")
    if report.quantifier_notice:
        console.print(report.quantifier_notice, style="yellow")
    if report.outputs:
        console.print(assignments(report.outputs))
    console.print(f"Выполнено шагов — {report.steps}")
    if report.violation:
        console.print(located(report.violation.message, report.violation.span), style="red")
        raise typer.Exit(1)


def _compare(example: ExampleProgram, report: VerificationReport) -> tuple[str, str]:
    if report.errors:
        return "ошибка", "\n".join(located(e.message, e.span) for e in report.errors)
    status = aggregate_status(f.status for f in report.functions)
    if status != example.expected.value:
        return status, f"ожидалось {example.expected.value}, получено {status}"
    if example.failing:
        failing = {vc.id for f in report.functions for vc in f.conditions if vc.status == "failed"}
        if failing != set(example.failing):
            expected_ids = ", ".join(example.failing)
            actual_ids = ", ".join(sorted(failing)) or "нет"
            return status, f"ожидались нарушения {expected_ids}, получены {actual_ids}"
    return status, ""


@app.command(help="Сверить вердикты и опровергнутые условия с каталогом примеров.")
def examples(solver: SolverOption = "z3") -> None:
    table = Table(title=f"Проверка примеров · {solver}", title_justify="left")
    table.add_column("Пример")
    table.add_column("Ожидалось")
    table.add_column("Получено")
    table.add_column("Время, мс", justify="right")
    problems: list[str] = []
    with create_container() as container:
        service = container.get(VerifierService)
        try:
            catalog = container.get(ProgramRepository).list_all()
        except (OSError, ValueError) as error:
            _error(f"Не удалось прочитать каталог примеров. {error}")
        if not catalog:
            _error("Каталог примеров пуст или не найден")
        for example in catalog:
            start = time.perf_counter()
            report = _verify(service, example.source, solver)
            elapsed = (time.perf_counter() - start) * 1000
            actual, detail = _compare(example, report)
            if detail:
                problems.append(f"{example.id} — {detail}")
            table.add_row(
                Text(example.id),
                example.expected.value,
                actual,
                f"{elapsed:.1f}",
                style="red" if detail else "green",
            )
    console.print(table)
    for problem in problems:
        console.print(problem, style="red")
    console.print(f"Совпало {len(catalog) - len(problems)} из {len(catalog)}")
    if problems:
        raise typer.Exit(1)


def main() -> None:
    app()


if __name__ == "__main__":
    main()
