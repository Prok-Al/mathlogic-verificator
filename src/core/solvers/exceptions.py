from core.lang.exceptions import Diagnostic, VerificatorError


class UnknownSolverError(VerificatorError):
    def __init__(self, name: str, available: list[str]) -> None:
        options = ", ".join(available)
        super().__init__([Diagnostic(f"Неизвестный решатель '{name}'. Доступны: {options}")])
