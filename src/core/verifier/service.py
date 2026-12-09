import time
from collections.abc import Iterable, Mapping

from core.interpreter.service import Interpreter
from core.interpreter.values import format_value, parse_value
from core.lang.exceptions import Diagnostic, VerificatorError
from core.lang.models import Function, Program, Type
from core.lang.printer import to_text
from core.parser.service import ParserService
from core.solvers.base import SmtLibExporter, Solver
from core.solvers.models import Failed, Proved, Unknown, Value
from core.solvers.registry import SolverRegistry
from core.typecheck.service import TypeChecker
from core.vc.models import VcKind, VerificationCondition
from core.vc.service import VcGenerator
from core.verifier.exceptions import UnknownFunctionError
from core.verifier.schemas import (
    DiagnosticSchema,
    ExplanationSchema,
    FunctionReport,
    RunReport,
    SpanSchema,
    Status,
    VcReport,
    VerificationReport,
    ViolationSchema,
)

NO_VIOLATION_MESSAGE = (
    "На этих входных данных интерпретатор не обнаружил нарушений: "
    "контрпример может опираться на кванторы, которые интерпретатор проверяет приближённо."
)


class VerifierService:
    """Run the whole pipeline: parse, type check, generate conditions, solve, explain."""

    def __init__(
        self,
        parser: ParserService,
        type_checker: TypeChecker,
        vc_generator: VcGenerator,
        solvers: SolverRegistry,
        interpreter: Interpreter,
    ) -> None:
        self._parser = parser
        self._type_checker = type_checker
        self._vc_generator = vc_generator
        self._solvers = solvers
        self._interpreter = interpreter

    def verify(self, source: str, solver: str) -> VerificationReport:
        """Verify every function of a program.

        Source errors are reported inside the result instead of being raised.

        Raises:
            UnknownSolverError: If no solver with the given name is registered.
        """
        backend = self._solvers.get(solver)
        try:
            program = self._load(source)
        except VerificatorError as error:
            return VerificationReport(solver=backend.name, functions=[], errors=_diagnostics(error))
        functions = [self._verify_function(function, backend) for function in program.functions]
        return VerificationReport(solver=backend.name, functions=functions, errors=[])

    def run(self, source: str, function_name: str, inputs: Mapping[str, str]) -> RunReport:
        try:
            function = _find_function(self._load(source), function_name)
            result = self._interpreter.run(function, _parse_inputs(function, inputs))
        except VerificatorError as error:
            return RunReport(
                function=function_name,
                outputs={},
                violation=None,
                steps=0,
                errors=_diagnostics(error),
            )
        return RunReport(
            function=function_name,
            outputs=_format_values(result.outputs),
            violation=ViolationSchema.from_domain(result.violation),
            steps=result.steps,
            errors=[],
        )

    def _load(self, source: str) -> Program:
        program = self._parser.parse(source)
        self._type_checker.check(program)
        return program

    def _verify_function(self, function: Function, backend: Solver) -> FunctionReport:
        started = time.perf_counter()
        env = function.env()
        conditions = [
            self._check_condition(function, env, vc, backend)
            for vc in self._vc_generator.generate(function)
        ]
        return FunctionReport(
            name=function.name,
            status=aggregate_status(report.status for report in conditions),
            conditions=conditions,
            duration_ms=int((time.perf_counter() - started) * 1000),
        )

    def _check_condition(
        self,
        function: Function,
        env: dict[str, Type],
        vc: VerificationCondition,
        backend: Solver,
    ) -> VcReport:
        verdict = backend.check(vc, env)
        smtlib = backend.to_smtlib(vc, env) if isinstance(backend, SmtLibExporter) else None
        status: Status
        counterexample: dict[str, str] | None = None
        reason: str | None = None
        explanation: ExplanationSchema | None = None
        match verdict:
            case Proved():
                status = "proved"
            case Failed(model=model):
                status = "failed"
                counterexample = _format_values(model)
                if vc.kind is VcKind.ENTRY:
                    explanation = self._explain(function, model)
            case Unknown(reason=unknown_reason):
                status = "unknown"
                reason = unknown_reason
        return VcReport(
            id=vc.id,
            kind=vc.kind,
            description=vc.description,
            span=SpanSchema.from_domain(vc.span),
            formula=to_text(vc.formula),
            smtlib=smtlib,
            status=status,
            counterexample=counterexample,
            reason=reason,
            explanation=explanation,
        )

    def _explain(self, function: Function, model: Mapping[str, Value]) -> ExplanationSchema | None:
        if any(param.name not in model for param in function.params):
            return None
        inputs = {param.name: model[param.name] for param in function.params}
        formatted_inputs = _format_values(inputs)
        try:
            result = self._interpreter.run(function, inputs)
        except VerificatorError as fault:
            first = fault.diagnostics[0] if fault.diagnostics else Diagnostic(str(fault))
            return ExplanationSchema(
                inputs=formatted_inputs,
                outputs={},
                message=first.message,
                span=SpanSchema.from_domain(first.span),
            )
        violation = result.violation
        return ExplanationSchema(
            inputs=formatted_inputs,
            outputs=_format_values(result.outputs),
            message=NO_VIOLATION_MESSAGE if violation is None else violation.message,
            span=None if violation is None else SpanSchema.from_domain(violation.span),
        )


def aggregate_status(statuses: Iterable[Status]) -> Status:
    collected = set(statuses)
    if "failed" in collected:
        return "failed"
    if "unknown" in collected:
        return "unknown"
    return "proved"


def _find_function(program: Program, name: str) -> Function:
    for function in program.functions:
        if function.name == name:
            return function
    raise UnknownFunctionError(name)


def _parse_inputs(function: Function, inputs: Mapping[str, str]) -> dict[str, Value]:
    diagnostics: list[Diagnostic] = []
    values: dict[str, Value] = {}
    expected = {param.name for param in function.params}
    for name in inputs.keys() - expected:
        diagnostics.append(Diagnostic(f"У функции '{function.name}' нет параметра '{name}'"))
    for param in function.params:
        if param.name not in inputs:
            message = f"Не задано значение параметра '{param.name}'"
            diagnostics.append(Diagnostic(message, param.span))
            continue
        try:
            values[param.name] = parse_value(inputs[param.name], param.type)
        except ValueError as error:
            diagnostics.append(Diagnostic(f"Параметр '{param.name}': {error}", param.span))
    if diagnostics:
        raise VerificatorError(diagnostics)
    return values


def _format_values(values: Mapping[str, Value]) -> dict[str, str]:
    return {name: format_value(value) for name, value in values.items()}


def _diagnostics(error: VerificatorError) -> list[DiagnosticSchema]:
    return [DiagnosticSchema.from_domain(diagnostic) for diagnostic in error.diagnostics]
