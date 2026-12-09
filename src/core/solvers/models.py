from dataclasses import dataclass
from fractions import Fraction

Value = int | bool | Fraction | list[int]


@dataclass(frozen=True, slots=True)
class Proved:
    pass


@dataclass(frozen=True, slots=True)
class Failed:
    model: dict[str, Value]


@dataclass(frozen=True, slots=True)
class Unknown:
    reason: str


Verdict = Proved | Failed | Unknown
