from dataclasses import dataclass, field
from typing import assert_never

from core.lang.builders import conjoin, implies, negate
from core.lang.models import (
    Assert,
    Assign,
    Assume,
    Command,
    Expr,
    If,
    IndexAssign,
    Seq,
    Skip,
    Store,
    Var,
    While,
)
from core.vc.models import VcKind, VerificationCondition
from core.wp.substitution import substitute


@dataclass(frozen=True, slots=True)
class WpResult:
    formula: Expr
    conditions: list[VerificationCondition] = field(default_factory=list)


class WpCalculator:
    def wp(self, command: Command, post: Expr, function: str) -> WpResult:
        """Compute the weakest precondition and collect loop conditions.

        Args:
            command (Command): Command to transform the postcondition through.
            post (Expr): Desired postcondition.
            function (str): Name of the enclosing function, used in condition ids.

        Returns:
            WpResult: Weakest precondition and conditions produced by nested loops.
        """
        match command:
            case Skip():
                return WpResult(post)
            case Assign(target, value):
                return WpResult(substitute(post, target, value))
            case IndexAssign(target, index, value):
                update = Store(Var(target), index, value, span=command.span)
                return WpResult(substitute(post, target, update))
            case Seq(commands):
                groups = []
                for item in reversed(commands):
                    result = self.wp(item, post, function)
                    post = result.formula
                    groups.append(result.conditions)
                return WpResult(post, [vc for group in reversed(groups) for vc in group])
            case If(condition, then_branch, else_branch):
                yes = self.wp(then_branch, post, function)
                no = self.wp(else_branch, post, function)
                formula = conjoin(
                    [implies(condition, yes.formula), implies(negate(condition), no.formula)]
                )
                return WpResult(formula, yes.conditions + no.conditions)
            case Assert(condition):
                return WpResult(conjoin([condition, post]))
            case Assume(condition):
                return WpResult(implies(condition, post))
            case While():
                return self._loop(command, post, function)
            case _:
                assert_never(command)

    def _loop(self, loop: While, post: Expr, function: str) -> WpResult:
        invariant = conjoin(loop.invariants)
        body = self.wp(loop.body, invariant, function)
        line = loop.span.line if loop.span else 0
        prefix = f"{function}/loop@{line}"
        where = f" (строка {line})" if loop.span else ""
        preserve = VerificationCondition(
            id=f"{prefix}/preserve",
            function=function,
            kind=VcKind.LOOP_PRESERVE,
            formula=implies(conjoin([invariant, loop.condition]), body.formula),
            span=loop.span,
            description=f"Инвариант цикла{where} сохраняется телом",
        )
        exit_condition = VerificationCondition(
            id=f"{prefix}/exit",
            function=function,
            kind=VcKind.LOOP_EXIT,
            formula=implies(conjoin([invariant, negate(loop.condition)]), post),
            span=loop.span,
            description=f"При выходе из цикла{where} выполняется постусловие",
        )
        return WpResult(invariant, [preserve, exit_condition, *body.conditions])
