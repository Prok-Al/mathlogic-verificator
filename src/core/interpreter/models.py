from dataclasses import dataclass
from enum import StrEnum

from core.lang.models import Span
from core.solvers.models import Value


class ViolationKind(StrEnum):
    REQUIRES = "requires"
    ENSURES = "ensures"
    ASSERT = "assert"
    INVARIANT_ENTRY = "invariant_entry"
    INVARIANT_PRESERVE = "invariant_preserve"


@dataclass(frozen=True, slots=True)
class Violation:
    kind: ViolationKind
    span: Span | None
    message: str


@dataclass(frozen=True, slots=True)
class ExecutionResult:
    outputs: dict[str, Value]
    final_state: dict[str, Value]
    violation: Violation | None
    steps: int
    stop_reason: str | None = None
    max_quantifier_radius: int | None = None
