from dataclasses import dataclass

from core.lang.models import Span


@dataclass(frozen=True, slots=True)
class Diagnostic:
    message: str
    span: Span | None = None

    def __str__(self) -> str:
        if self.span is None:
            return self.message
        return f"Строка {self.span.line}, столбец {self.span.column}: {self.message}"


class VerificatorError(Exception):
    """Base class for user-facing errors carrying source diagnostics."""

    def __init__(self, diagnostics: list[Diagnostic]) -> None:
        self.diagnostics = diagnostics
        super().__init__("\n".join(str(diagnostic) for diagnostic in diagnostics))
