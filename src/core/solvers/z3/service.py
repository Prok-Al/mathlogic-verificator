from decimal import Decimal
from fractions import Fraction
from math import ceil
from time import monotonic

import z3

from core.lang.models import Type
from core.solvers.base import Solver
from core.solvers.models import Failed, Proved, Unknown, Value, Verdict
from core.solvers.z3.axioms import (
    binary_gcd_rules,
    ground_gcd_rules,
    missing_gcd_facts,
    quantified_gcd_rules,
)
from core.solvers.z3.translator import PolyTerm, Term, Translator
from core.vc.models import VerificationCondition

MAX_MODEL_REFINEMENTS = 64
SMALL_VALUE_LIMIT = 3
MAX_MODEL_COEFFICIENTS = 1_000_000
MAX_ARRAY_STORES = 10_000
MAX_SELECT_COEFFICIENTS = 10_000


class Z3Solver(Solver):
    name = "z3"

    def __init__(self, timeout_ms: int, poly_max_len: int) -> None:
        self._timeout_ms = timeout_ms
        self.poly_max_len: int = max(0, poly_max_len)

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
        hints = [
            term.length <= min(self.poly_max_len, MAX_MODEL_COEFFICIENTS)
            for term in translator.variables.values()
            if isinstance(term, PolyTerm)
        ]
        refinements = 0
        while refinements <= MAX_MODEL_REFINEMENTS:
            if deadline is not None:
                remaining_ms = ceil((deadline - monotonic()) * 1_000)
                if remaining_ms <= 0:
                    return Unknown("timeout")
                solver.set(timeout=max(1, remaining_ms // 2) if hints else remaining_ms)

            result = solver.check(*hints)
            # Small inputs help find witnesses, but only an unrestricted check can prove a VC.
            if hints and result != z3.sat:
                hints = []
                continue
            if result == z3.unsat:
                return Proved()
            if result == z3.unknown:
                return Unknown(_unknown_reason(solver.reason_unknown(), deadline))
            model = solver.model()
            if not translator.has_quantified_gcd:
                facts = missing_gcd_facts(model, translator.gcd, translator.ground_gcd_calls)
                if facts:
                    solver.add(*facts)
                    refinements += 1
                    if refinements == 1:
                        hints.extend(
                            z3.Abs(term) <= SMALL_VALUE_LIMIT
                            for term in translator.variables.values()
                            if z3.is_int(term)
                        )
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
                    rule(translator.gcd, *call.children())
                    for call in sorted(translator.ground_gcd_calls, key=lambda term: term.get_id())
                    for rule in (ground_gcd_rules, binary_gcd_rules)
                )
            )

        return solver, translator

    def _counterexample(
        self, model: z3.ModelRef, translator: Translator, deadline: float | None
    ) -> dict[str, Value] | Unknown:
        values = {}
        coefficient_budget = MAX_MODEL_COEFFICIENTS
        for name, term in translator.variables.items():
            if deadline is not None and monotonic() >= deadline:
                return Unknown("timeout")
            value = self._value(model, term, deadline, coefficient_budget)
            if isinstance(value, Unknown):
                return value
            if isinstance(value, list):
                coefficient_budget -= len(value)
            values[name] = value
        if deadline is not None and monotonic() >= deadline:
            return Unknown("timeout")
        return values

    @staticmethod
    def _value(
        model: z3.ModelRef,
        term: Term,
        deadline: float | None,
        coefficient_budget: int = MAX_MODEL_COEFFICIENTS,
    ) -> Value | Unknown:
        if isinstance(term, PolyTerm):
            return _polynomial_value(model, term, deadline, coefficient_budget)

        value = model.eval(term, model_completion=True)
        if z3.is_bool(value):
            return bool(z3.is_true(value))
        if z3.is_int_value(value):
            return _integer(value)
        if z3.is_rational_value(value):
            return Fraction(_integer(value.numerator()), _integer(value.denominator()))
        return Unknown("Z3 вернул алгебраическое значение для рациональной переменной")


def _unknown_reason(reason: str, deadline: float | None) -> str:
    """Report every expired Z3 time limit with the canonical ``timeout`` reason."""
    if reason == "timeout":
        return "timeout"
    if deadline is not None and (reason == "canceled" or monotonic() >= deadline):
        return "timeout"
    return reason


def _integer(value: z3.IntNumRef) -> int:
    return int(Decimal(value.as_string()))


def _polynomial_value(
    model: z3.ModelRef, term: PolyTerm, deadline: float | None, coefficient_budget: int
) -> list[int] | Unknown:
    """Extract an exact, replayable list within fixed allocation and evaluation budgets.

    Constant arrays with stores need one model evaluation, not one per coefficient.
    Other array interpretations use bounded pointwise evaluation. No prefix is ever
    returned as a complete polynomial, even when the solver timeout is disabled.
    """
    length = _integer(model.eval(term.length, model_completion=True))
    if length > coefficient_budget:
        return Unknown(
            f"Контрпример содержит многочлен длины {Decimal(length)}; "
            f"оставшийся лимит полного извлечения коэффициентов — {coefficient_budget}"
        )
    if length == 0:
        return []

    array = model.eval(term.coefficients, model_completion=True)
    updates: dict[int, int] = {}
    stores = 0
    while z3.is_store(array) and stores < MAX_ARRAY_STORES:
        if deadline is not None and monotonic() >= deadline:
            return Unknown("timeout")
        index, value = array.arg(1), array.arg(2)
        if not z3.is_int_value(index) or not z3.is_int_value(value):
            break
        position = _integer(index)
        if 0 <= position < length and position not in updates:
            updates[position] = _integer(value)
        array = array.arg(0)
        stores += 1
    if z3.is_const_array(array) and z3.is_int_value(array.arg(0)):
        if deadline is not None and monotonic() >= deadline:
            return Unknown("timeout")
        coefficients = [_integer(array.arg(0))] * length
        for position, value in updates.items():
            coefficients[position] = value
        return coefficients

    if length > MAX_SELECT_COEFFICIENTS:
        return Unknown(
            f"Контрпример содержит многочлен длины {Decimal(length)} "
            "со сложным массивом коэффициентов; "
            f"лимит поэлементного извлечения — {MAX_SELECT_COEFFICIENTS}"
        )
    coefficients = []
    for index in range(length):
        if deadline is not None and monotonic() >= deadline:
            return Unknown("timeout")
        coefficient = model.eval(z3.Select(term.coefficients, index), model_completion=True)
        if not z3.is_int_value(coefficient):
            return Unknown("Z3 не смог вычислить целочисленный коэффициент контрпримера")
        coefficients.append(_integer(coefficient))
    return coefficients
