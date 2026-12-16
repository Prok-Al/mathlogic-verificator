from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class PVar:
    number: int


@dataclass(frozen=True, slots=True)
class PConst:
    value: bool


@dataclass(frozen=True, slots=True)
class PNot:
    operand: Proposition


@dataclass(frozen=True, slots=True)
class PAnd:
    left: Proposition
    right: Proposition


@dataclass(frozen=True, slots=True)
class POr:
    left: Proposition
    right: Proposition


Proposition = PVar | PConst | PNot | PAnd | POr
Clause = tuple[int, ...]


@dataclass(frozen=True, slots=True)
class Abstraction:
    formula: Proposition
    variables: dict[str, int]
    exact: bool


@dataclass(frozen=True, slots=True)
class Cnf:
    clauses: list[Clause]
    num_vars: int
