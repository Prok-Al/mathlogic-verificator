from dataclasses import replace
from fractions import Fraction

import pytest

from core.interpreter.exceptions import RuntimeFault
from core.interpreter.models import ExecutionResult, Violation, ViolationKind
from core.interpreter.service import Interpreter
from core.lang.exceptions import Diagnostic, VerificatorError
from core.lang.models import (
    BinaryOp,
    BinaryOperator,
    BoolLit,
    Command,
    Function,
    If,
    IntLit,
    Program,
    Seq,
    Skip,
    Span,
    Type,
    Var,
    VarDecl,
    While,
)
from core.parser.exceptions import ParseError
from core.parser.service import ParserService
from core.solvers.base import Solver
from core.solvers.exceptions import UnknownSolverError
from core.solvers.models import Failed, Proved, Unknown, Value, Verdict
from core.solvers.registry import SolverRegistry
from core.typecheck.service import TypeChecker
from core.vc.models import VcKind, VerificationCondition
from core.vc.service import VcGenerator
from core.verifier import service as verifier_module
from core.verifier.schemas import Status
from core.verifier.service import VerifierService, aggregate_status
from core.wp.service import WpCalculator

LINE_3 = Span(line=3, column=3, end_line=3, end_column=20)

FUNCTION = Function(
    name="f",
    params=(VarDecl("a", Type.INT), VarDecl("b", Type.INT)),
    returns=(VarDecl("r", Type.INT),),
    locals=(),
    requires=(),
    ensures=(),
    body=Seq(()),
)

FORMULA = BinaryOp(BinaryOperator.GT, Var("a"), IntLit(0))


def condition(kind: VcKind, suffix: str) -> VerificationCondition:
    return VerificationCondition(
        id=f"f/{suffix}",
        function="f",
        kind=kind,
        formula=FORMULA,
        span=LINE_3,
        description="описание",
    )


class FakeParser(ParserService):
    def __init__(self, error: VerificatorError | None = None) -> None:
        self._error = error

    def parse(self, source: str) -> Program:
        if self._error is not None:
            raise self._error
        return Program((FUNCTION,))


class FakeTypeChecker(TypeChecker):
    def check(self, program: Program) -> None:
        return None


class FakeVcGenerator(VcGenerator):
    def __init__(self, conditions: list[VerificationCondition]) -> None:
        super().__init__(WpCalculator())
        self._conditions = conditions

    def generate(self, function: Function) -> list[VerificationCondition]:
        return self._conditions


class FakeSolver(Solver):
    name = "fake"

    def __init__(self, verdicts: dict[str, Verdict]) -> None:
        self._verdicts = verdicts

    def check(self, vc: VerificationCondition, env: dict[str, Type]) -> Verdict:
        return self._verdicts[vc.id]


class FakeInterpreter(Interpreter):
    def __init__(self, result: ExecutionResult | None = None, fault: RuntimeFault | None = None):
        super().__init__(max_steps=10, quantifier_range=1)
        self._result = result
        self._fault = fault
        self.calls: list[dict[str, Value]] = []

    def run(self, function: Function, inputs: dict[str, Value]) -> ExecutionResult:
        self.calls.append(inputs)
        if self._fault is not None:
            raise self._fault
        assert self._result is not None
        return self._result


@pytest.fixture(autouse=True)
def plain_values(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(verifier_module, "format_value", str)
    monkeypatch.setattr(verifier_module, "parse_value", lambda text, _type: int(text))


def make_service(
    conditions: list[VerificationCondition],
    verdicts: dict[str, Verdict],
    interpreter: Interpreter | None = None,
    parser: ParserService | None = None,
) -> VerifierService:
    return VerifierService(
        parser=parser or FakeParser(),
        type_checker=FakeTypeChecker(),
        vc_generator=FakeVcGenerator(conditions),
        solvers=SolverRegistry([FakeSolver(verdicts)]),
        interpreter=interpreter or FakeInterpreter(),
    )


def test_all_proved_conditions_give_proved_function() -> None:
    entry = condition(VcKind.ENTRY, "entry")
    service = make_service([entry], {entry.id: Proved()})

    report = service.verify("source", "fake")

    function = report.functions[0]
    assert report.errors == []
    assert function.status == "proved"
    assert function.conditions[0].formula == "a > 0"
    assert function.conditions[0].smtlib is None
    assert function.conditions[0].span is not None
    assert function.conditions[0].span.line == 3


def test_failed_entry_condition_is_explained_by_interpreter() -> None:
    entry = condition(VcKind.ENTRY, "entry")
    violation = Violation(ViolationKind.INVARIANT_ENTRY, LINE_3, "Инвариант нарушен")
    interpreter = FakeInterpreter(
        ExecutionResult(outputs={"r": 0}, final_state={}, violation=violation, steps=3)
    )
    service = make_service([entry], {entry.id: Failed({"a": 0, "b": 0})}, interpreter)

    report = service.verify("source", "fake")

    vc_report = report.functions[0].conditions[0]
    assert report.functions[0].status == "failed"
    assert vc_report.counterexample == {"a": "0", "b": "0"}
    assert vc_report.explanation is not None
    assert vc_report.explanation.message == "Инвариант нарушен"
    assert vc_report.explanation.outputs == {"r": "0"}
    assert interpreter.calls == [{"a": 0, "b": 0}]


def test_runtime_fault_becomes_explanation() -> None:
    entry = condition(VcKind.ENTRY, "entry")
    fault = RuntimeFault([Diagnostic("Деление на ноль", LINE_3)])
    service = make_service(
        [entry],
        {entry.id: Failed({"a": 1, "b": 0})},
        FakeInterpreter(fault=fault),
    )

    explanation = service.verify("source", "fake").functions[0].conditions[0].explanation

    assert explanation is not None
    assert explanation.message == "Деление на ноль"


def test_loop_condition_is_not_explained() -> None:
    preserve = condition(VcKind.LOOP_PRESERVE, "loop@3/preserve")
    interpreter = FakeInterpreter()
    service = make_service([preserve], {preserve.id: Failed({"a": 1})}, interpreter)

    vc_report = service.verify("source", "fake").functions[0].conditions[0]

    assert vc_report.status == "failed"
    assert vc_report.explanation is None
    assert interpreter.calls == []


def test_model_without_all_parameters_is_not_explained() -> None:
    entry = condition(VcKind.ENTRY, "entry")
    service = make_service([entry], {entry.id: Failed({"a": Fraction(1, 2)})})

    vc_report = service.verify("source", "fake").functions[0].conditions[0]

    assert vc_report.counterexample == {"a": "1/2"}
    assert vc_report.explanation is None


def test_unknown_condition() -> None:
    entry = condition(VcKind.ENTRY, "entry")
    service = make_service([entry], {entry.id: Unknown("timeout")})

    vc_report = service.verify("source", "fake").functions[0].conditions[0]

    assert vc_report.status == "unknown"
    assert vc_report.reason == "timeout"


def test_parse_errors_are_reported_not_raised() -> None:
    error = ParseError([Diagnostic("ожидалось ';'", LINE_3)])
    service = make_service([], {}, parser=FakeParser(error))

    report = service.verify("source", "fake")

    assert report.functions == []
    assert report.errors[0].message == "ожидалось ';'"


def test_unknown_solver_is_raised() -> None:
    with pytest.raises(UnknownSolverError):
        make_service([], {}).verify("source", "z3")


@pytest.mark.parametrize(
    ("statuses", "expected"),
    [
        ([], "proved"),
        (["proved", "proved"], "proved"),
        (["proved", "unknown"], "unknown"),
        (["unknown", "failed"], "failed"),
    ],
)
def test_aggregate_status(statuses: list[Status], expected: Status) -> None:
    assert aggregate_status(statuses) == expected


def test_run_reports_outputs() -> None:
    interpreter = FakeInterpreter(
        ExecutionResult(outputs={"r": 6}, final_state={}, violation=None, steps=7)
    )
    service = make_service([], {}, interpreter)

    report = service.run("source", "f", {"a": "12", "b": "18"})

    assert report.errors == []
    assert report.outputs == {"r": "6"}
    assert report.steps == 7
    assert interpreter.calls == [{"a": 12, "b": 18}]


def test_run_reports_missing_and_extra_inputs() -> None:
    report = make_service([], {}).run("source", "f", {"a": "1", "c": "2"})

    messages = [error.message for error in report.errors]
    assert "У функции 'f' нет параметра 'c'" in messages
    assert "Не задано значение параметра 'b'" in messages


def test_run_reports_unknown_function() -> None:
    report = make_service([], {}).run("source", "g", {})

    assert report.errors[0].message == "Функция 'g' не найдена в программе"


class ProgramParser(ParserService):
    def __init__(self, program: Program) -> None:
        self._program = program

    def parse(self, source: str) -> Program:
        return self._program


def nested_program(kind: str, depth: int) -> Program:
    body: Command = Skip()
    for _ in range(depth):
        if kind == "if":
            body = If(BoolLit(True), Seq((body,)), Skip())
        else:
            body = While(BoolLit(False), (BoolLit(True),), None, Seq((body,)))
    return Program((replace(FUNCTION, params=(), returns=(), body=Seq((body,))),))


def nested_service(kind: str, depth: int) -> VerifierService:
    return VerifierService(
        parser=ProgramParser(nested_program(kind, depth)),
        type_checker=TypeChecker(),
        vc_generator=VcGenerator(WpCalculator()),
        solvers=SolverRegistry([FakeSolver({"f/entry": Proved()})]),
        interpreter=Interpreter(max_steps=1000, quantifier_range=1),
    )


@pytest.mark.parametrize(("kind", "depth"), [("if", 600), ("while", 400)])
def test_verify_reports_deep_ast_without_a_verdict(kind: str, depth: int) -> None:
    report = nested_service(kind, depth).verify("source", "fake")

    assert report.functions == []
    assert len(report.errors) == 1
    assert "глубина вложенности" in report.errors[0].message
    assert report.errors[0].span is None


def test_run_reports_deep_ast_without_outputs() -> None:
    report = nested_service("if", 600).run("source", "f", {})

    assert report.outputs == {}
    assert report.violation is None
    assert report.steps == 0
    assert len(report.errors) == 1
    assert "глубина вложенности" in report.errors[0].message


def test_run_can_execute_deep_while_ast_when_no_recursion_limit_is_hit() -> None:
    report = nested_service("while", 400).run("source", "f", {})

    assert report.errors == []
    assert report.violation is None
    assert report.steps == 1


def test_shallow_ast_still_verifies_and_runs() -> None:
    service = nested_service("if", 10)

    verified = service.verify("source", "fake")
    executed = service.run("source", "f", {})

    assert verified.errors == []
    assert verified.functions[0].status == "proved"
    assert executed.errors == []
    assert executed.steps == 11


def raise_recursion(*_args: object, **_kwargs: object) -> None:
    raise RecursionError("internal recursion details")


@pytest.mark.parametrize(
    ("target", "method"),
    [
        (FakeParser, "parse"),
        (FakeTypeChecker, "check"),
        (FakeVcGenerator, "generate"),
        (FakeSolver, "check"),
        (FakeInterpreter, "run"),
        (verifier_module, "to_text"),
        (verifier_module, "format_value"),
    ],
)
def test_verify_handles_recursion_across_the_pipeline(
    monkeypatch: pytest.MonkeyPatch, target: object, method: str
) -> None:
    entry = condition(VcKind.ENTRY, "entry")
    interpreter = FakeInterpreter(
        ExecutionResult(outputs={"r": 6}, final_state={}, violation=None, steps=7)
    )
    service = make_service([entry], {entry.id: Failed({"a": 1, "b": 2})}, interpreter)
    monkeypatch.setattr(target, method, raise_recursion)

    report = service.verify("source", "fake")

    assert report.solver == "fake"
    assert report.functions == []
    assert len(report.errors) == 1
    assert "глубина вложенности" in report.errors[0].message
    assert "internal recursion details" not in report.errors[0].message


@pytest.mark.parametrize(
    ("target", "method"),
    [
        (FakeParser, "parse"),
        (FakeTypeChecker, "check"),
        (FakeInterpreter, "run"),
        (verifier_module, "parse_value"),
        (verifier_module, "format_value"),
    ],
)
def test_run_handles_recursion_across_the_pipeline(
    monkeypatch: pytest.MonkeyPatch, target: object, method: str
) -> None:
    interpreter = FakeInterpreter(
        ExecutionResult(outputs={"r": 6}, final_state={}, violation=None, steps=7)
    )
    service = make_service([], {}, interpreter)
    monkeypatch.setattr(target, method, raise_recursion)

    report = service.run("source", "f", {"a": "1", "b": "2"})

    assert report.function == "f"
    assert report.outputs == {}
    assert report.violation is None
    assert report.stop_reason is None
    assert report.quantifier_notice is None
    assert report.steps == 0
    assert len(report.errors) == 1
    assert "глубина вложенности" in report.errors[0].message


def test_recursion_discards_already_verified_functions(monkeypatch: pytest.MonkeyPatch) -> None:
    entry = condition(VcKind.ENTRY, "entry")
    service = make_service(
        [entry],
        {entry.id: Proved()},
        parser=ProgramParser(Program((FUNCTION, replace(FUNCTION, name="g")))),
    )

    def generate(function: Function) -> list[VerificationCondition]:
        if function.name == "g":
            raise RecursionError
        return [entry]

    monkeypatch.setattr(FakeVcGenerator, "generate", lambda _self, function: generate(function))

    report = service.verify("source", "fake")

    assert report.functions == []
    assert "глубина вложенности" in report.errors[0].message
