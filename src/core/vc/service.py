from collections import Counter
from dataclasses import replace

from core.lang.builders import conjoin, implies
from core.lang.models import Function, Span
from core.vc.models import VcKind, VerificationCondition
from core.vc.simplifier import simplify
from core.wp.service import WpCalculator


class VcGenerator:
    def __init__(self, wp_calculator: WpCalculator) -> None:
        self._wp_calculator = wp_calculator

    def generate(self, function: Function) -> list[VerificationCondition]:
        """Emit the entry obligation followed by independent loop obligations."""
        result = self._wp_calculator.wp(function.body, conjoin(function.ensures), function.name)
        entry = VerificationCondition(
            id=f"{function.name}/entry",
            function=function.name,
            kind=VcKind.ENTRY,
            formula=simplify(implies(conjoin(function.requires), result.formula)),
            span=_header(function.span),
            description=f"Предусловие функции '{function.name}' достаточно для входа в тело",
        )
        conditions = [entry]
        counts: Counter[str] = Counter()
        for vc in sorted(result.conditions, key=_position):
            counts[vc.id] += 1
            identifier = vc.id
            if counts[vc.id] > 1:
                prefix, kind = vc.id.rsplit("/", 1)
                identifier = f"{prefix}:{counts[vc.id]}/{kind}"
            conditions.append(
                replace(vc, id=identifier, formula=simplify(vc.formula), span=_header(vc.span))
            )
        return conditions


def _header(span: Span | None) -> Span | None:
    """Anchor a multiline node at its first character without guessing the header length."""
    if span is None or span.line == span.end_line:
        return span
    return Span(span.line, span.column, span.line, span.column + 1)


def _position(vc: VerificationCondition) -> tuple[int, int]:
    return (vc.span.line, vc.span.column) if vc.span else (0, 0)
