from core.lang.exceptions import Diagnostic, VerificatorError


class UnknownFunctionError(VerificatorError):
    def __init__(self, name: str) -> None:
        super().__init__([Diagnostic(f"Функция '{name}' не найдена в программе")])
