from collections.abc import Iterable

from core.solvers.base import Solver
from core.solvers.exceptions import UnknownSolverError


class SolverRegistry:
    def __init__(self, solvers: Iterable[Solver]) -> None:
        self._solvers = {solver.name: solver for solver in solvers}

    def get(self, name: str) -> Solver:
        try:
            return self._solvers[name]
        except KeyError:
            raise UnknownSolverError(name, self.names()) from None

    def names(self) -> list[str]:
        return list(self._solvers)
