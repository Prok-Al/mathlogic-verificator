from dataclasses import dataclass, field

from core.lang.models import Command, Expr
from core.vc.models import VerificationCondition


@dataclass(frozen=True, slots=True)
class WpResult:
    formula: Expr
    conditions: list[VerificationCondition] = field(default_factory=list)


class WpCalculator:
    def wp(self, command: Command, post: Expr, function: str) -> WpResult:
        """Compute the weakest precondition and collect loop conditions.

        Args:
            command (Command): Command to transform the postcondition through.
            post (Expr): Postcondition.
            function (str): Name of the enclosing function, used in condition ids.

        Returns:
            WpResult: Weakest precondition and conditions produced by nested loops.
        """
        raise NotImplementedError
