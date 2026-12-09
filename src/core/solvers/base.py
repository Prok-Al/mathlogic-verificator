from abc import ABC, abstractmethod
from typing import ClassVar, Protocol, runtime_checkable

from core.lang.models import Type
from core.solvers.models import Verdict
from core.vc.models import VerificationCondition


class Solver(ABC):
    name: ClassVar[str]

    @abstractmethod
    def check(self, vc: VerificationCondition, env: dict[str, Type]) -> Verdict:
        """Decide validity of a verification condition.

        Args:
            vc (VerificationCondition): Condition whose free variables are universally quantified.
            env (dict[str, Type]): Types of the enclosing function variables.

        Returns:
            Verdict: ``Proved`` if valid, ``Failed`` with a counterexample, otherwise ``Unknown``.
        """


@runtime_checkable
class SmtLibExporter(Protocol):
    def to_smtlib(self, vc: VerificationCondition, env: dict[str, Type]) -> str: ...
