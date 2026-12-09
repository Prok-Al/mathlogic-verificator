from dataclasses import dataclass
from enum import StrEnum


class ExpectedVerdict(StrEnum):
    PROVED = "proved"
    FAILED = "failed"
    UNKNOWN = "unknown"


@dataclass(frozen=True, slots=True)
class ExampleProgram:
    id: str
    file: str
    title: str
    description: str
    expected: ExpectedVerdict
    failing: tuple[str, ...]
    source: str
