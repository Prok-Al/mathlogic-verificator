from abc import ABC, abstractmethod
from typing import ClassVar, Protocol, runtime_checkable

from core.lang.models import Type
from core.solvers.models import Verdict
from core.vc.models import VerificationCondition


class Solver(ABC):
    name: ClassVar[str]
    poly_max_len: int | None = None

    @abstractmethod
    def check(self, vc: VerificationCondition, env: dict[str, Type]) -> Verdict:
        """Decide validity of a verification condition.

        Args:
            vc (VerificationCondition): Condition whose free variables are universally quantified.
            env (dict[str, Type]): Types of the enclosing function variables.

        Returns:
            Verdict: ``Proved`` if valid, ``Failed`` with a counterexample, otherwise ``Unknown``.
        """

    def check_with_smtlib(
        self, vc: VerificationCondition, env: dict[str, Type]
    ) -> tuple[Verdict, str | None]:
        """Return the verdict and the corresponding solver input when available."""
        verdict = self.check(vc, env)
        return verdict, self.to_smtlib(vc, env) if isinstance(self, SmtLibExporter) else None


@runtime_checkable
class SmtLibExporter(Protocol):
    def to_smtlib(self, vc: VerificationCondition, env: dict[str, Type]) -> str: ...
