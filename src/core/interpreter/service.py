from core.interpreter.models import ExecutionResult
from core.lang.models import Function
from core.solvers.models import Value


class Interpreter:
    def __init__(self, max_steps: int, quantifier_range: int) -> None:
        self._max_steps = max_steps
        self._quantifier_range = quantifier_range

    def run(self, function: Function, inputs: dict[str, Value]) -> ExecutionResult:
        """Execute a function on concrete inputs checking its annotations.

        Raises:
            RuntimeFault: On division by zero, out-of-range index, uninitialized read
                or step limit overflow.
        """
        raise NotImplementedError
