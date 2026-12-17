from fractions import Fraction
from typing import assert_never

from core.interpreter.evaluator import Evaluator, check_index, fault
from core.interpreter.models import ExecutionResult, Violation, ViolationKind
from core.lang.models import (
    Assert,
    Assign,
    Assume,
    Command,
    Expr,
    Function,
    If,
    IndexAssign,
    Seq,
    Skip,
    Type,
    While,
)
from core.solvers.models import Value
from shared.config import DEFAULT_QUANTIFIER_MAX_ITERATIONS

_MESSAGES = {
    ViolationKind.REQUIRES: "Нарушено предусловие",
    ViolationKind.ENSURES: "Нарушено постусловие",
    ViolationKind.ASSERT: "Нарушено утверждение",
    ViolationKind.INVARIANT_ENTRY: "Нарушен инвариант при входе в цикл",
    ViolationKind.INVARIANT_PRESERVE: "Нарушен инвариант после итерации цикла",
}


def _assigned(value: Value, target: Type) -> Value:
    if isinstance(value, list):
        return value.copy()
    if target is Type.RAT:
        return Fraction(value)
    return value


class Interpreter:
    def __init__(
        self,
        max_steps: int,
        quantifier_range: int,
        quantifier_max_iterations: int = DEFAULT_QUANTIFIER_MAX_ITERATIONS,
    ) -> None:
        self._max_steps = max_steps
        self._quantifier_range = quantifier_range
        self._quantifier_max_iterations = quantifier_max_iterations

    def run(self, function: Function, inputs: dict[str, Value]) -> ExecutionResult:
        """Execute a function on concrete inputs checking its annotations.

        Args:
            function: A type-checked function.
            inputs: Values of its parameters.

        Returns:
            The initialized outputs, final state and first violation, if any.

        Raises:
            RuntimeFault: On division by zero, out-of-range index, uninitialized read
                or exceeding the command or quantifier iteration limits.
        """
        state: dict[str, Value] = {}
        for param in function.params:
            if param.name not in inputs:
                fault(param, f"Не задано значение параметра '{param.name}'")
            state[param.name] = _assigned(inputs[param.name], param.type)
        evaluator = Evaluator(state, self._quantifier_range, self._quantifier_max_iterations)
        return _Execution(function, evaluator, self._max_steps).run()


class _Execution:
    """Keep mutable execution state local to one invocation of the shared interpreter."""

    def __init__(self, function: Function, evaluator: Evaluator, max_steps: int) -> None:
        self._function = function
        self._types = function.env()
        self._evaluator = evaluator
        self._max_steps = max_steps
        self._steps = 0

    def _check(self, conditions: tuple[Expr, ...], kind: ViolationKind) -> Violation | None:
        for condition in conditions:
            if not self._evaluator.evaluate(condition):
                return Violation(kind, condition.span, _MESSAGES[kind])
        return None

    def _result(
        self, violation: Violation | None, *, stop_reason: str | None = None
    ) -> ExecutionResult:
        state = self._evaluator.state
        outputs = {
            decl.name: state[decl.name] for decl in self._function.returns if decl.name in state
        }
        return ExecutionResult(
            outputs={} if stop_reason else outputs,
            final_state=state,
            violation=violation,
            steps=self._steps,
            stop_reason=stop_reason,
            max_quantifier_radius=self._evaluator.max_quantifier_radius,
        )

    def run(self) -> ExecutionResult:
        """Count executable statements, including each loop guard, but not grouping nodes."""
        violation = self._check(self._function.requires, ViolationKind.REQUIRES)
        if violation:
            return self._result(violation)

        evaluate = self._evaluator.evaluate
        pending: list[tuple[Command, bool]] = [(self._function.body, False)]
        while pending:
            command, returning = pending.pop()
            if isinstance(command, Seq):
                pending.extend((child, False) for child in reversed(command.commands))
                continue
            if returning:
                assert isinstance(command, While)
                violation = self._check(command.invariants, ViolationKind.INVARIANT_PRESERVE)
                if violation:
                    return self._result(violation)
            if self._steps >= self._max_steps:
                fault(command, f"Превышен лимит шагов ({self._max_steps})")
            self._steps += 1
            match command:
                case Skip():
                    pass
                case Assign(target, value):
                    self._evaluator.state[target] = _assigned(evaluate(value), self._types[target])
                case IndexAssign(target, index, value):
                    poly = self._evaluator.read(command, target)
                    position = evaluate(index)
                    assert isinstance(poly, list)
                    assert isinstance(position, int)
                    check_index(command, poly, position)
                    item = evaluate(value)
                    assert isinstance(item, int)
                    poly[position] = item
                case If(condition, then_branch, else_branch):
                    branch = then_branch if evaluate(condition) else else_branch
                    pending.append((branch, False))
                case While(condition, invariants, _, body):
                    if not returning:
                        violation = self._check(invariants, ViolationKind.INVARIANT_ENTRY)
                        if violation:
                            return self._result(violation)
                    if evaluate(condition):
                        pending.extend(((command, True), (body, False)))
                case Assert(condition):
                    if not evaluate(condition):
                        kind = ViolationKind.ASSERT
                        return self._result(
                            Violation(kind, command.span or condition.span, _MESSAGES[kind])
                        )
                case Assume(condition):
                    if not evaluate(condition):
                        return self._result(
                            None, stop_reason="Допущение не выполнено. Запуск остановлен на assume."
                        )
                case _:
                    assert_never(command)

        violation = self._check(self._function.ensures, ViolationKind.ENSURES)
        if not violation:
            for decl in self._function.returns:
                self._evaluator.read(decl, decl.name)
        return self._result(violation)
