from core.lang.builders import negate
from core.lang.models import Type
from core.solvers.base import Solver
from core.solvers.dpll.abstraction import abstract
from core.solvers.dpll.cnf import to_cnf
from core.solvers.dpll.dpll import solve
from core.solvers.models import Failed, Proved, Unknown, Verdict
from core.vc.models import VerificationCondition


class DpllSolver(Solver):
    name = "dpll"

    def check(self, vc: VerificationCondition, env: dict[str, Type]) -> Verdict:
        result = abstract(negate(vc.formula), env)
        model = solve(to_cnf(result.formula))
        if model is None:
            return Proved()
        if not result.exact:
            return Unknown("Формула содержит арифметику; булева абстракция выполнима")
        return Failed(
            {
                name: model[result.variables[name]] if name in result.variables else False
                for name, kind in env.items()
                if kind is Type.BOOL
            }
        )
