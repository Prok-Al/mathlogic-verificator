from core.lang.models import Expr, Program, Type


def infer_type(expr: Expr, env: dict[str, Type]) -> Type:
    raise NotImplementedError


class TypeChecker:
    def check(self, program: Program) -> None:
        """Validate declarations and types of every function.

        Raises:
            TypeCheckError: With all collected diagnostics if the program is ill-typed.
        """
        raise NotImplementedError
