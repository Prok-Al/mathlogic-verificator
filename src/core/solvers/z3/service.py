from decimal import Decimal
from fractions import Fraction
from math import ceil
from time import monotonic

import z3

from core.lang.models import Type
from core.solvers.base import Solver
from core.solvers.models import Failed, Proved, Unknown, Value, Verdict
from core.solvers.z3.axioms import gcd_rules, missing_gcd_facts, quantified_gcd_rules
from core.solvers.z3.translator import PolyTerm, Term, Translator
from core.vc.models import VerificationCondition

MAX_MODEL_REFINEMENTS = 64
SMALL_VALUE_LIMIT = 3


class Z3Solver(Solver):
    name = "z3"

    def __init__(self, timeout_ms: int, poly_max_len: int) -> None:
        self._timeout_ms = timeout_ms
        self.poly_max_len = max(0, poly_max_len)

    def check(self, vc: VerificationCondition, env: dict[str, Type]) -> Verdict:
        solver, translator = self._problem(vc, env)
        return self._solve(solver, translator)

    def check_with_smtlib(
        self, vc: VerificationCondition, env: dict[str, Type]
    ) -> tuple[Verdict, str]:
        """Export the exact assertions used for the verdict, including GCD refinements."""
        solver, translator = self._problem(vc, env)
        verdict = self._solve(solver, translator)
        return verdict, str(solver.to_smt2())

    def _solve(self, solver: z3.Solver, translator: Translator) -> Verdict:
        deadline = monotonic() + self._timeout_ms / 1_000 if self._timeout_ms else None
        hints: list[z3.BoolRef] = []
        refinements = 0
        while refinements <= MAX_MODEL_REFINEMENTS:
            if deadline is not None:
                remaining_ms = ceil((deadline - monotonic()) * 1_000)
                if remaining_ms <= 0:
                    return Unknown("timeout")
                solver.set(timeout=remaining_ms)

            result = solver.check(*hints)
            # Small inputs help find witnesses, but only an unrestricted check can prove a VC.
            if hints and result != z3.sat:
                hints = []
                continue
            if result == z3.unsat:
                return Proved()
            if result == z3.unknown:
                return Unknown(solver.reason_unknown())
            model = solver.model()
            if not translator.has_quantified_gcd:
                facts = missing_gcd_facts(model, translator.gcd, translator.ground_gcd_calls)
                if facts:
                    solver.add(*facts)
                    refinements += 1
                    if refinements == 1:
                        hints = [
                            z3.Abs(term) <= SMALL_VALUE_LIMIT
                            for term in translator.variables.values()
                            if z3.is_int(term)
                        ]
                    continue

            counterexample = self._counterexample(model, translator, deadline)
            if isinstance(counterexample, Unknown):
                return counterexample
            return Failed(counterexample)
        return Unknown("Не удалось уточнить модель НОД за отведённое число шагов")

    def to_smtlib(self, vc: VerificationCondition, env: dict[str, Type]) -> str:
        solver, translator = self._problem(vc, env)
        if translator.ground_gcd_calls and not translator.has_quantified_gcd:
            self._solve(solver, translator)
        return str(solver.to_smt2())

    @staticmethod
    def _problem(vc: VerificationCondition, env: dict[str, Type]) -> tuple[z3.Solver, Translator]:
        context = z3.Context()
        translator = Translator(context, env)
        solver = z3.Solver(ctx=context)
        solver.add(*translator.assumptions(), z3.Not(translator.formula(vc.formula)))
        if translator.has_quantified_gcd:
            solver.add(quantified_gcd_rules(translator.gcd))
        else:
            solver.add(
                *(
                    gcd_rules(translator.gcd, *call.children())
                    for call in translator.ground_gcd_calls
                )
            )

        return solver, translator

    def _counterexample(
        self, model: z3.ModelRef, translator: Translator, deadline: float | None
    ) -> dict[str, Value] | Unknown:
        values = {}
        for name, term in translator.variables.items():
            value = self._value(model, term, deadline)
            if isinstance(value, Unknown):
                return value
            values[name] = value
        return values

    @staticmethod
    def _value(model: z3.ModelRef, term: Term, deadline: float | None) -> Value | Unknown:
        if isinstance(term, PolyTerm):
            length = _integer(model.eval(term.length, model_completion=True))
            coefficients = []
            for index in range(length):
                if deadline is not None and monotonic() >= deadline:
                    return Unknown("timeout")
                coefficient = model.eval(z3.Select(term.coefficients, index), model_completion=True)
                coefficients.append(_integer(coefficient))
            return coefficients

        value = model.eval(term, model_completion=True)
        if z3.is_bool(value):
            return bool(z3.is_true(value))
        if z3.is_int_value(value):
            return _integer(value)
        if z3.is_rational_value(value):
            return Fraction(_integer(value.numerator()), _integer(value.denominator()))
        return Unknown("Z3 вернул алгебраическое значение для рациональной переменной")


def _integer(value: z3.IntNumRef) -> int:
    return int(Decimal(value.as_string()))
