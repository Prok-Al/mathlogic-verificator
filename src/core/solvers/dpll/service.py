from core.lang.models import Type
from core.solvers.base import Solver
from core.solvers.models import Verdict
from core.vc.models import VerificationCondition


class DpllSolver(Solver):
    name = "dpll"

    def check(self, vc: VerificationCondition, env: dict[str, Type]) -> Verdict:
        raise NotImplementedError
