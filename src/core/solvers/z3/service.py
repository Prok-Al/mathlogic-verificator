from core.lang.models import Type
from core.solvers.base import Solver
from core.solvers.models import Verdict
from core.vc.models import VerificationCondition


class Z3Solver(Solver):
    name = "z3"

    def __init__(self, timeout_ms: int, poly_max_len: int) -> None:
        self._timeout_ms = timeout_ms
        self._poly_max_len = poly_max_len

    def check(self, vc: VerificationCondition, env: dict[str, Type]) -> Verdict:
        raise NotImplementedError

    def to_smtlib(self, vc: VerificationCondition, env: dict[str, Type]) -> str:
        raise NotImplementedError
