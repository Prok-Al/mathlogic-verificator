from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


class Type(StrEnum):
    INT = "int"
    RAT = "rat"
    BOOL = "bool"
    POLY = "poly"


@dataclass(frozen=True, slots=True)
class Span:
    line: int
    column: int
    end_line: int
    end_column: int


@dataclass(frozen=True, slots=True)
class Node:
    span: Span | None = field(default=None, compare=False, kw_only=True)


class UnaryOperator(StrEnum):
    NEG = "-"
    NOT = "!"


class BinaryOperator(StrEnum):
    ADD = "+"
    SUB = "-"
    MUL = "*"
    DIV = "/"
    INT_DIV = "div"
    MOD = "%"
    EQ = "=="
    NE = "!="
    LT = "<"
    LE = "<="
    GT = ">"
    GE = ">="
    AND = "&&"
    OR = "||"
    IMPLIES = "==>"
    IFF = "<==>"


COMPARISON_OPERATORS = frozenset(
    {
        BinaryOperator.EQ,
        BinaryOperator.NE,
        BinaryOperator.LT,
        BinaryOperator.LE,
        BinaryOperator.GT,
        BinaryOperator.GE,
    }
)

LOGICAL_OPERATORS = frozenset(
    {
        BinaryOperator.AND,
        BinaryOperator.OR,
        BinaryOperator.IMPLIES,
        BinaryOperator.IFF,
    }
)


class Quantifier(StrEnum):
    FORALL = "forall"
    EXISTS = "exists"


class Builtin(StrEnum):
    LEN = "len"
    ZEROS = "zeros"
    ABS = "abs"
    GCD = "gcd"


@dataclass(frozen=True, slots=True)
class IntLit(Node):
    value: int


@dataclass(frozen=True, slots=True)
class BoolLit(Node):
    value: bool


@dataclass(frozen=True, slots=True)
class Var(Node):
    name: str


@dataclass(frozen=True, slots=True)
class UnaryOp(Node):
    op: UnaryOperator
    operand: Expr


@dataclass(frozen=True, slots=True)
class BinaryOp(Node):
    op: BinaryOperator
    left: Expr
    right: Expr


@dataclass(frozen=True, slots=True)
class Quantified(Node):
    quantifier: Quantifier
    var: str
    var_type: Type
    body: Expr


@dataclass(frozen=True, slots=True)
class Index(Node):
    target: Expr
    index: Expr


@dataclass(frozen=True, slots=True)
class Call(Node):
    func: Builtin
    args: tuple[Expr, ...]


@dataclass(frozen=True, slots=True)
class Store(Node):
    """Functional polynomial update produced by wp for ``p[i] := e``.

    It never appears in parsed programs, only in generated formulas.
    """

    target: Expr
    index: Expr
    value: Expr


Expr = IntLit | BoolLit | Var | UnaryOp | BinaryOp | Quantified | Index | Call | Store


@dataclass(frozen=True, slots=True)
class Skip(Node):
    pass


@dataclass(frozen=True, slots=True)
class Assign(Node):
    target: str
    value: Expr


@dataclass(frozen=True, slots=True)
class IndexAssign(Node):
    target: str
    index: Expr
    value: Expr


@dataclass(frozen=True, slots=True)
class Seq(Node):
    commands: tuple[Command, ...]


@dataclass(frozen=True, slots=True)
class If(Node):
    condition: Expr
    then_branch: Command
    else_branch: Command


@dataclass(frozen=True, slots=True)
class While(Node):
    condition: Expr
    invariants: tuple[Expr, ...]
    variant: Expr | None
    body: Command


@dataclass(frozen=True, slots=True)
class Assert(Node):
    condition: Expr


@dataclass(frozen=True, slots=True)
class Assume(Node):
    condition: Expr


Command = Skip | Assign | IndexAssign | Seq | If | While | Assert | Assume


@dataclass(frozen=True, slots=True)
class VarDecl(Node):
    name: str
    type: Type


@dataclass(frozen=True, slots=True)
class Function(Node):
    name: str
    params: tuple[VarDecl, ...]
    returns: tuple[VarDecl, ...]
    locals: tuple[VarDecl, ...]
    requires: tuple[Expr, ...]
    ensures: tuple[Expr, ...]
    body: Command

    def declarations(self) -> tuple[VarDecl, ...]:
        return self.params + self.returns + self.locals

    def env(self) -> dict[str, Type]:
        return {declaration.name: declaration.type for declaration in self.declarations()}


@dataclass(frozen=True, slots=True)
class Program(Node):
    functions: tuple[Function, ...]
