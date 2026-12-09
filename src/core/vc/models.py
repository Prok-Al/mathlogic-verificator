from dataclasses import dataclass
from enum import StrEnum

from core.lang.models import Expr, Span


class VcKind(StrEnum):
    ENTRY = "entry"
    LOOP_PRESERVE = "loop_preserve"
    LOOP_EXIT = "loop_exit"


@dataclass(frozen=True, slots=True)
class VerificationCondition:
    id: str
    function: str
    kind: VcKind
    formula: Expr
    span: Span | None
    description: str
