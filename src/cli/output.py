from collections.abc import Iterable, Mapping

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text

from core.vc.models import VcKind
from core.verifier.schemas import FunctionReport, SpanSchema, Status, VcReport

console = Console(markup=False, highlight=False)
_LABELS = {
    "proved": ("✔ Доказано", "green"),
    "failed": ("✘ Опровергнуто", "red"),
    "unknown": ("? Неизвестно", "yellow"),
}


def verdict(status: Status) -> Text:
    label, color = _LABELS[status]
    return Text(label, style=color)


def summary(status: Status, functions: Iterable[FunctionReport]) -> Text:
    if status == "failed" and not any(
        vc.kind is VcKind.ENTRY and vc.status == "failed"
        for function in functions
        for vc in function.conditions
    ):
        return Text("✘ Не доказано", style="yellow")
    return verdict(status)


def located(message: str, span: SpanSchema | None) -> str:
    if span is None:
        return message
    return f"Строка {span.line}, столбец {span.column}. {message}"


def assignments(values: Mapping[str, str], previews: Mapping[str, str] | None = None) -> str:
    display = previews or {}
    return ", ".join(f"{key} = {display.get(key, value)}" for key, value in values.items())


def _counterexample(vc: VcReport) -> Panel:
    lines = []
    if vc.kind is not VcKind.ENTRY:
        lines.append(
            "Произвольное состояние на итерации цикла может быть недостижимо при запуске. "
            "Проверьте инвариант и тело цикла."
        )
    if vc.counterexample:
        lines.append(assignments(vc.counterexample, vc.counterexample_previews))
    else:
        lines.append("Формула опровергнута без значений переменных")
    explanation = vc.explanation
    if explanation:
        if explanation.inputs:
            inputs = assignments(explanation.inputs, vc.counterexample_previews)
            lines.append(f"Входные данные — {inputs}")
        if explanation.outputs:
            lines.append(f"Результат — {assignments(explanation.outputs)}")
        lines.append(located(explanation.message, explanation.span))
    return Panel(Text("\n".join(lines)), title=f"Контрпример · {vc.id}", border_style="red")


def show_function(function: FunctionReport, show_smt: bool) -> None:
    table = Table(title=f"Функция {function.name}", title_justify="left")
    table.add_column("Статус", no_wrap=True)
    table.add_column("Строка", justify="right")
    table.add_column("Условие корректности")
    for vc in function.conditions:
        line = str(vc.span.line) if vc.span else "—"
        table.add_row(verdict(vc.status), line, Text(vc.description))
    console.print(table)
    for vc in function.conditions:
        if vc.status == "failed":
            console.print(_counterexample(vc))
        if vc.reason:
            console.print(f"{vc.id} — {vc.reason}", style="yellow")
        if show_smt and vc.smtlib:
            console.print(f"SMT-LIB · {vc.id}", style="bold")
            console.print(vc.smtlib, soft_wrap=True)
    console.print(
        function.name, summary(function.status, [function]), f"({function.duration_ms} мс)"
    )
