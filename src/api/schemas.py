from typing import Literal, Self

from pydantic import BaseModel, Field

from core.library.models import ExampleProgram, ExpectedVerdict


class VerifyRequest(BaseModel):
    source: str
    solver: Literal["z3", "dpll"] = "z3"


class RunRequest(BaseModel):
    source: str
    function: str
    inputs: dict[str, str] = Field(default_factory=dict)


class ExampleSummary(BaseModel):
    id: str
    title: str
    description: str
    expected: ExpectedVerdict

    @classmethod
    def from_domain(cls, example: ExampleProgram) -> Self:
        return cls(
            id=example.id,
            title=example.title,
            description=example.description,
            expected=example.expected,
        )


class ExampleDetail(ExampleSummary):
    file: str
    failing: list[str]
    source: str

    @classmethod
    def from_domain(cls, example: ExampleProgram) -> Self:
        return cls(
            id=example.id,
            title=example.title,
            description=example.description,
            expected=example.expected,
            file=example.file,
            failing=list(example.failing),
            source=example.source,
        )
