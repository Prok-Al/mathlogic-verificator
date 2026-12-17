from typing import Literal, Self

from pydantic import BaseModel, Field

from core.interpreter.models import Violation, ViolationKind
from core.lang.exceptions import Diagnostic
from core.lang.models import Span
from core.vc.models import VcKind

Status = Literal["proved", "failed", "unknown"]


class SpanSchema(BaseModel):
    line: int
    column: int
    end_line: int
    end_column: int

    @classmethod
    def from_domain(cls, span: Span | None) -> Self | None:
        if span is None:
            return None
        return cls(
            line=span.line,
            column=span.column,
            end_line=span.end_line,
            end_column=span.end_column,
        )


class DiagnosticSchema(BaseModel):
    message: str
    span: SpanSchema | None

    @classmethod
    def from_domain(cls, diagnostic: Diagnostic) -> Self:
        return cls(message=diagnostic.message, span=SpanSchema.from_domain(diagnostic.span))


class ExplanationSchema(BaseModel):
    inputs: dict[str, str]
    outputs: dict[str, str]
    message: str
    span: SpanSchema | None


class VcReport(BaseModel):
    id: str
    kind: VcKind
    description: str
    span: SpanSchema | None
    formula: str
    smtlib: str | None
    status: Status
    counterexample: dict[str, str] | None
    counterexample_previews: dict[str, str] = Field(default_factory=dict)
    reason: str | None
    explanation: ExplanationSchema | None


class FunctionReport(BaseModel):
    name: str
    status: Status
    conditions: list[VcReport]
    duration_ms: int


class VerificationReport(BaseModel):
    solver: str
    functions: list[FunctionReport]
    errors: list[DiagnosticSchema]


class ViolationSchema(BaseModel):
    kind: ViolationKind
    message: str
    span: SpanSchema | None

    @classmethod
    def from_domain(cls, violation: Violation | None) -> Self | None:
        if violation is None:
            return None
        return cls(
            kind=violation.kind,
            message=violation.message,
            span=SpanSchema.from_domain(violation.span),
        )


class RunReport(BaseModel):
    function: str
    stop_reason: str | None = None
    quantifier_notice: str | None = None
    outputs: dict[str, str]
    violation: ViolationSchema | None
    steps: int
    errors: list[DiagnosticSchema]
