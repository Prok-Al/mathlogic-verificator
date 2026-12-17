from dataclasses import replace
from decimal import Decimal
from typing import Literal

from lark import Token, Transformer_NonRecursive, v_args
from lark.tree import Meta

from core.lang.exceptions import Diagnostic
from core.lang.models import (
    Assert,
    Assign,
    Assume,
    BinaryOp,
    BinaryOperator,
    BoolLit,
    Builtin,
    Call,
    Command,
    Expr,
    Function,
    If,
    Index,
    IndexAssign,
    IntLit,
    Program,
    Quantified,
    Quantifier,
    Seq,
    Skip,
    Span,
    Store,
    Type,
    UnaryOp,
    UnaryOperator,
    Var,
    VarDecl,
    While,
)
from core.parser.exceptions import ParseError

TYPE_ALIASES = {"цел": Type.INT, "рац": Type.RAT, "лог": Type.BOOL, "полином": Type.POLY}
QUANTIFIER_ALIASES = {
    "для_всех": Quantifier.FORALL,
    "∀": Quantifier.FORALL,
    "существует": Quantifier.EXISTS,
    "∃": Quantifier.EXISTS,
}
BINARY_ALIASES = {
    "∧": BinaryOperator.AND,
    "∨": BinaryOperator.OR,
    "→": BinaryOperator.IMPLIES,
    "↔": BinaryOperator.IFF,
    "≠": BinaryOperator.NE,
    "≤": BinaryOperator.LE,
    "≥": BinaryOperator.GE,
    "дел": BinaryOperator.INT_DIV,
    "mod": BinaryOperator.MOD,
    "ост": BinaryOperator.MOD,
}

type Spec = tuple[Literal["requires", "ensures"], Expr]


def _span(meta: Meta) -> Span:
    return Span(meta.line, meta.column, meta.end_line, meta.end_column)


def token_span(token: Token) -> Span:
    line, column = token.line, token.column
    end_line, end_column = token.end_line, token.end_column
    assert line is not None
    assert column is not None
    assert end_line is not None
    assert end_column is not None
    return Span(line, column, end_line, end_column)


@v_args(meta=True, inline=True)
class AstTransformer(Transformer_NonRecursive[Token, Program]):
    def start(self, meta: Meta, *functions: Function) -> Program:
        return Program(functions, span=_span(meta))

    def function(
        self,
        meta: Meta,
        name: Token,
        params: tuple[VarDecl, ...],
        returns: tuple[VarDecl, ...],
        specs: tuple[Spec, ...],
        body: tuple[tuple[VarDecl, ...], Seq],
    ) -> Function:
        local_decls, commands = body
        requires = tuple(expr for kind, expr in specs if kind == "requires")
        ensures = tuple(expr for kind, expr in specs if kind == "ensures")
        return Function(
            str(name), params, returns, local_decls, requires, ensures, commands, span=_span(meta)
        )

    def params(self, meta: Meta, *params: VarDecl) -> tuple[VarDecl, ...]:
        return params

    def param(self, meta: Meta, name: Token, var_type: Type) -> VarDecl:
        return VarDecl(str(name), var_type, span=_span(meta))

    def type(self, meta: Meta, token: Token) -> Type:
        name = str(token)
        return TYPE_ALIASES[name] if name in TYPE_ALIASES else Type(name)

    def specs(self, meta: Meta, *specs: Spec) -> tuple[Spec, ...]:
        return specs

    def requires(self, meta: Meta, expr: Expr) -> Spec:
        return "requires", expr

    def ensures(self, meta: Meta, expr: Expr) -> Spec:
        return "ensures", expr

    def function_body(
        self, meta: Meta, declarations: tuple[VarDecl, ...], statements: tuple[Command, ...]
    ) -> tuple[tuple[VarDecl, ...], Seq]:
        return declarations, Seq(statements, span=_span(meta))

    def local_decls(self, meta: Meta, *groups: tuple[VarDecl, ...]) -> tuple[VarDecl, ...]:
        return tuple(decl for group in groups for decl in group)

    def local_decl(
        self, meta: Meta, names: tuple[Token, ...], var_type: Type
    ) -> tuple[VarDecl, ...]:
        return tuple(VarDecl(str(name), var_type, span=token_span(name)) for name in names)

    def names(self, meta: Meta, *names: Token) -> tuple[Token, ...]:
        return names

    def block(self, meta: Meta, statements: tuple[Command, ...]) -> Seq:
        return Seq(statements, span=_span(meta))

    def statements(self, meta: Meta, *statements: Command) -> tuple[Command, ...]:
        return statements

    def assign(self, meta: Meta, target: Token, value: Expr) -> Assign:
        return Assign(str(target), value, span=_span(meta))

    def index_assign(self, meta: Meta, target: Token, index: Expr, value: Expr) -> IndexAssign:
        return IndexAssign(str(target), index, value, span=_span(meta))

    def if_stmt(
        self, meta: Meta, condition: Expr, then_branch: Seq, else_branch: Command | None = None
    ) -> If:
        span = _span(meta)
        if else_branch is None:
            else_branch = Skip(
                span=Span(span.end_line, span.end_column, span.end_line, span.end_column)
            )
        return If(condition, then_branch, else_branch, span=span)

    def while_stmt(
        self,
        meta: Meta,
        condition: Expr,
        invariants: tuple[Expr, ...],
        variant: Expr | None,
        body: Seq,
    ) -> While:
        return While(condition, invariants, variant, body, span=_span(meta))

    def invariants(self, meta: Meta, *invariants: Expr) -> tuple[Expr, ...]:
        return invariants

    def variant(self, meta: Meta, expr: Expr | None = None) -> Expr | None:
        return expr

    def assert_stmt(self, meta: Meta, condition: Expr) -> Assert:
        return Assert(condition, span=_span(meta))

    def assume_stmt(self, meta: Meta, condition: Expr) -> Assume:
        return Assume(condition, span=_span(meta))

    def skip_stmt(self, meta: Meta) -> Skip:
        return Skip(span=_span(meta))

    def quantified(
        self, meta: Meta, token: Token, var: Token, var_type: Type, body: Expr
    ) -> Quantified:
        name = str(token)
        quantifier = QUANTIFIER_ALIASES[name] if name in QUANTIFIER_ALIASES else Quantifier(name)
        return Quantified(quantifier, str(var), var_type, body, span=_span(meta))

    def binary(self, meta: Meta, left: Expr, token: Token, right: Expr) -> BinaryOp:
        name = str(token)
        op = BINARY_ALIASES[name] if name in BINARY_ALIASES else BinaryOperator(name)
        return BinaryOp(op, left, right, span=_span(meta))

    def unary(self, meta: Meta, op: Token, operand: Expr) -> UnaryOp:
        return UnaryOp(
            UnaryOperator.NEG if op == "-" else UnaryOperator.NOT, operand, span=_span(meta)
        )

    def index(self, meta: Meta, target: Expr, index: Expr) -> Index:
        return Index(target, index, span=_span(meta))

    def integer(self, meta: Meta, token: Token) -> IntLit:
        return IntLit(int(Decimal(str(token))), span=_span(meta))

    def true_literal(self, meta: Meta) -> BoolLit:
        return BoolLit(True, span=_span(meta))

    def false_literal(self, meta: Meta) -> BoolLit:
        return BoolLit(False, span=_span(meta))

    def variable(self, meta: Meta, token: Token) -> Var:
        return Var(str(token), span=_span(meta))

    def call(self, meta: Meta, token: Token, args: tuple[Expr, ...]) -> Call | Store:
        if token == "store":
            if len(args) != 3:
                raise ParseError([Diagnostic("Функция store ожидает 3 аргумента", _span(meta))])
            return Store(*args, span=_span(meta))
        try:
            builtin = Builtin(str(token))
        except ValueError:
            diagnostic = Diagnostic(f"Неизвестная функция '{token}'", token_span(token))
            raise ParseError([diagnostic]) from None
        return Call(builtin, args, span=_span(meta))

    def grouped(self, meta: Meta, expr: Expr) -> Expr:
        return replace(expr, span=_span(meta))

    def args(self, meta: Meta, *args: Expr) -> tuple[Expr, ...]:
        return args
