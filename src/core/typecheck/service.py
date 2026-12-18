from collections import Counter
from typing import assert_never

from core.lang.exceptions import Diagnostic
from core.lang.models import (
    COMPARISON_OPERATORS,
    LOGICAL_OPERATORS,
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
    Node,
    Program,
    Quantified,
    Seq,
    Skip,
    Store,
    Type,
    UnaryOp,
    UnaryOperator,
    Var,
    While,
)
from core.typecheck.exceptions import TypeCheckError

_SIGNATURES = {
    Builtin.ABS: ((Type.INT,), Type.INT),
    Builtin.LEN: ((Type.POLY,), Type.INT),
    Builtin.ZEROS: ((Type.INT,), Type.POLY),
    Builtin.GCD: ((Type.INT, Type.INT), Type.INT),
}
_NUMERIC = {Type.INT, Type.RAT}


def infer_type(expr: Expr, env: dict[str, Type]) -> Type:
    """Infer a formula's type, including logical builtins and generated stores."""
    checker = _Checker(env)
    result = checker.infer(expr, annotation=True)
    if checker.errors or result is None:
        raise TypeCheckError(checker.errors)
    return result


class TypeChecker:
    def check(self, program: Program) -> None:
        """Validate declarations and types of every function.

        Raises:
            TypeCheckError: With all collected diagnostics if the program is ill-typed.
        """
        errors: list[Diagnostic] = []
        names: set[str] = set()
        for function in program.functions:
            checker = _Checker({})
            if function.name in names:
                checker.error(function, f"Функция '{function.name}' уже объявлена")
            names.add(function.name)
            checker.check_function(function)
            errors.extend(checker.errors)
        if errors:
            raise TypeCheckError(errors)


class _Checker:
    def __init__(self, env: dict[str, Type]) -> None:
        self.env = env
        self.params: set[str] = set()
        self.errors: list[Diagnostic] = []

    def error(self, node: Node, message: str) -> None:
        self.errors.append(Diagnostic(message, node.span))

    def check_function(self, function: Function) -> None:
        self.params = {param.name for param in function.params}
        for decl in function.declarations():
            if decl.name in self.env:
                self.error(decl, f"Переменная '{decl.name}' уже объявлена")
            else:
                self.env[decl.name] = decl.type
        for spec in function.requires:
            self.expect(spec, Type.BOOL, annotation=True, parameters_only=True)
        for spec in function.ensures:
            self.expect(spec, Type.BOOL, annotation=True)
        self.command(function.body)

    def lookup(self, node: Node, name: str) -> Type | None:
        if name not in self.env:
            self.error(node, f"Переменная '{name}' не объявлена")
        return self.env.get(name)

    def expect(
        self,
        expr: Expr,
        expected: Type | None,
        *,
        annotation: bool,
        parameters_only: bool = False,
    ) -> None:
        self.require(
            expr,
            self.infer(expr, annotation=annotation, parameters_only=parameters_only),
            expected,
        )

    def require(self, expr: Expr, actual: Type | None, expected: Type | None) -> None:
        if expected is None or actual is None or expected == actual:
            return
        if expected is Type.RAT and actual is Type.INT:
            return
        self.error(expr, f"Ожидался тип {expected.value}, получен {actual.value}")

    def command(self, cmd: Command) -> None:
        match cmd:
            case Skip():
                return
            case Seq(commands):
                for part in commands:
                    self.command(part)
            case Assign(_, value):
                self.expect(value, self.assignment_type(cmd), annotation=False)
            case IndexAssign(target, index, value):
                target_type = self.assignment_type(cmd)
                if target_type is not None and target_type is not Type.POLY:
                    self.error(cmd, f"Переменная '{target}' должна иметь тип poly")
                self.expect(index, Type.INT, annotation=False)
                self.expect(value, Type.INT, annotation=False)
            case If(condition, then_branch, else_branch):
                self.expect(condition, Type.BOOL, annotation=False)
                self.command(then_branch)
                self.command(else_branch)
            case While(condition, invariants, variant, body):
                self.expect(condition, Type.BOOL, annotation=False)
                for invariant in invariants:
                    self.expect(invariant, Type.BOOL, annotation=True)
                if variant is not None:
                    self.expect(variant, Type.INT, annotation=True)
                self.command(body)
            case Assert(condition) | Assume(condition):
                self.expect(condition, Type.BOOL, annotation=True)
            case _:
                assert_never(cmd)

    def assignment_type(self, cmd: Assign | IndexAssign) -> Type | None:
        if cmd.target in self.params:
            self.error(cmd, f"Нельзя присваивать параметру '{cmd.target}'")
        return self.lookup(cmd, cmd.target)

    def infer(self, expr: Expr, *, annotation: bool, parameters_only: bool = False) -> Type | None:
        """Infer each shared node once per scope, isolating quantified variables."""
        bound: Counter[str] = Counter()
        types: dict[int, Type | None] = {}
        outer_scopes: list[dict[int, Type | None]] = []
        pending = [(expr, False)]

        def check(child: Expr, expected: Type) -> None:
            self.require(child, types[id(child)], expected)

        while pending:
            node, ready = pending.pop()
            if not ready:
                if id(node) in types:
                    continue
                children: tuple[Expr, ...]
                match node:
                    case IntLit() | BoolLit() | Var():
                        children = ()
                    case UnaryOp(_, operand):
                        children = (operand,)
                    case BinaryOp(_, left, right):
                        children = (left, right)
                    case Call(args=args):
                        children = args
                    case Index(target, index):
                        children = (target, index)
                    case Store(target, index, value):
                        if not annotation:
                            self.error(node, "Вызов store разрешён только в аннотациях")
                        children = (target, index, value)
                    case Quantified(_, name, var_type, body):
                        if not annotation:
                            self.error(node, "Кванторы разрешены только в аннотациях")
                        if name in self.env:
                            self.error(node, f"Имя '{name}' уже занято переменной функции")
                        if var_type is not Type.INT:
                            self.error(node, "Переменная квантора должна иметь тип int")
                        bound[name] += 1
                        outer_scopes.append(types)
                        types = {}
                        children = (body,)
                    case _:
                        assert_never(node)
                if children:
                    pending.append((node, True))
                    pending.extend((child, False) for child in reversed(children))
                    continue

            kind: Type | None
            match node:
                case IntLit():
                    kind = Type.INT
                case BoolLit():
                    kind = Type.BOOL
                case Var(name):
                    kind = Type.INT if bound[name] else self.lookup(node, name)
                    if (
                        parameters_only
                        and not bound[name]
                        and name in self.env
                        and name not in self.params
                    ):
                        self.error(
                            node, "В предусловии можно использовать только параметры функции"
                        )
                case UnaryOp(UnaryOperator.NOT, operand):
                    check(operand, Type.BOOL)
                    kind = Type.BOOL
                case UnaryOp(operand=operand):
                    kind = types[id(operand)]
                    if kind is not None and kind not in _NUMERIC:
                        self.error(node, "Унарный минус требует число")
                        kind = None
                case BinaryOp(op, left, right):
                    if op in LOGICAL_OPERATORS or op in {
                        BinaryOperator.INT_DIV,
                        BinaryOperator.MOD,
                    }:
                        kind = Type.BOOL if op in LOGICAL_OPERATORS else Type.INT
                        check(left, kind)
                        check(right, kind)
                    else:
                        kind = self.binary(node, types[id(left)], types[id(right)])
                case Call(func, args):
                    if func is Builtin.GCD and not annotation:
                        self.error(node, "Вызов gcd разрешён только в аннотациях")
                    params, kind = _SIGNATURES[func]
                    if len(args) != len(params):
                        self.error(node, f"Для {func.value} требуется аргументов: {len(params)}")
                    for arg, expected in zip(args, params, strict=False):
                        check(arg, expected)
                case Index(target, index):
                    check(target, Type.POLY)
                    check(index, Type.INT)
                    kind = Type.INT
                case Store(target, index, value):
                    check(target, Type.POLY)
                    check(index, Type.INT)
                    check(value, Type.INT)
                    kind = Type.POLY
                case Quantified(_, name, _, body):
                    bound[name] -= 1
                    check(body, Type.BOOL)
                    types = outer_scopes.pop()
                    kind = Type.BOOL
                case _:
                    assert_never(node)
            types[id(node)] = kind
        return types[id(expr)]

    def binary(self, expr: BinaryOp, left: Type | None, right: Type | None) -> Type | None:
        op = expr.op
        equality = op in {BinaryOperator.EQ, BinaryOperator.NE}
        invalid = False
        for operand, kind in ((expr.left, left), (expr.right, right)):
            if kind is Type.POLY or (kind is Type.BOOL and not equality):
                self.error(operand, f"Оператор '{op.value}' неприменим к типу {kind.value}")
                invalid = True
        if invalid or left is None or right is None:
            return None
        if equality and (left is Type.BOOL) != (right is Type.BOOL):
            self.error(expr, f"Оператор '{op.value}' неприменим к {left.value} и {right.value}")
            return None
        if op in COMPARISON_OPERATORS:
            return Type.BOOL
        if op is BinaryOperator.DIV or Type.RAT in (left, right):
            return Type.RAT
        return Type.INT
