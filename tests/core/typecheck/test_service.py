import pytest

from core.lang.builders import TRUE
from core.lang.models import (
    Assert,
    Assign,
    Assume,
    BinaryOp,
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
from core.lang.models import BinaryOperator as Op
from core.typecheck.exceptions import TypeCheckError
from core.typecheck.service import TypeChecker, infer_type

one = IntLit(1)
x, p, q = Var("x"), Var("p"), Var("q")
env = {"x": Type.INT, "p": Type.POLY, "q": Type.RAT}
gcd = Call(Builtin.GCD, (x, one))
positive = BinaryOp(Op.GT, gcd, one)


def program(body: Command, specs: tuple[Expr, ...] = ()) -> Program:
    params = (VarDecl("x", Type.INT), VarDecl("p", Type.POLY))
    results = (VarDecl("r", Type.INT), VarDecl("d", Type.POLY), VarDecl("q", Type.RAT))
    return Program((Function("f", params, results, (), specs, specs, body),))


@pytest.mark.parametrize(
    ("expr", "expected"),
    [
        (BinaryOp(Op.ADD, x, one), Type.INT),
        (BinaryOp(Op.MUL, q, one), Type.RAT),
        (BinaryOp(Op.DIV, x, one), Type.RAT),
        (BinaryOp(Op.INT_DIV, x, one), Type.INT),
        (BinaryOp(Op.MOD, x, one), Type.INT),
        (BinaryOp(Op.EQ, q, one), Type.BOOL),
        (BinaryOp(Op.LT, x, q), Type.BOOL),
        (BinaryOp(Op.NE, TRUE, TRUE), Type.BOOL),
        (BinaryOp(Op.IFF, TRUE, positive), Type.BOOL),
        (UnaryOp(UnaryOperator.NEG, q), Type.RAT),
        (Call(Builtin.ABS, (x,)), Type.INT),
        (Call(Builtin.LEN, (p,)), Type.INT),
        (Call(Builtin.ZEROS, (x,)), Type.POLY),
        (Index(p, x), Type.INT),
        (Store(p, x, one), Type.POLY),
        (Quantified(Quantifier.EXISTS, "i", Type.INT, BinaryOp(Op.GT, Var("i"), x)), Type.BOOL),
    ],
)
def test_infer_type(expr: Expr, expected: Type) -> None:
    assert infer_type(expr, env) is expected


@pytest.mark.parametrize(
    "expr",
    [
        Var("missing"),
        BinaryOp(Op.MOD, q, x),
        BinaryOp(Op.INT_DIV, x, q),
        BinaryOp(Op.EQ, p, p),
        BinaryOp(Op.NE, p, x),
        BinaryOp(Op.LT, TRUE, TRUE),
        BinaryOp(Op.ADD, TRUE, x),
        BinaryOp(Op.EQ, TRUE, x),
        BinaryOp(Op.AND, TRUE, x),
        UnaryOp(UnaryOperator.NOT, x),
        UnaryOp(UnaryOperator.NEG, p),
        Call(Builtin.GCD, (x,)),
        Call(Builtin.ABS, (one, one)),
        Call(Builtin.LEN, (x,)),
        Call(Builtin.ZEROS, (q,)),
        Index(x, x),
        Index(p, q),
        Store(p, x, TRUE),
        Quantified(Quantifier.FORALL, "x", Type.INT, TRUE),
        Quantified(Quantifier.EXISTS, "i", Type.RAT, TRUE),
        Quantified(Quantifier.EXISTS, "i", Type.INT, one),
    ],
)
def test_invalid_expression(expr: Expr) -> None:
    with pytest.raises(TypeCheckError) as error:
        infer_type(expr, env)
    assert error.value.diagnostics


@pytest.mark.parametrize(
    "cmd",
    [
        Assign("y", one),
        Assign("x", one),
        IndexAssign("p", one, one),
        Assign("r", q),
        Assign("r", BinaryOp(Op.DIV, x, one)),
        Assign("r", gcd),
        Assign("d", Store(p, x, one)),
        IndexAssign("r", one, one),
        IndexAssign("d", q, one),
        IndexAssign("d", one, q),
        If(one, Skip(), Skip()),
        If(positive, Skip(), Skip()),
        If(Quantified(Quantifier.EXISTS, "i", Type.INT, TRUE), Skip(), Skip()),
        While(Quantified(Quantifier.FORALL, "i", Type.INT, TRUE), (), None, Skip()),
        While(positive, (), None, Skip()),
        While(x, (), None, Skip()),
        While(TRUE, (x,), None, Skip()),
        Assert(x),
        Assume(x),
    ],
)
def test_invalid_command(cmd: Command) -> None:
    with pytest.raises(TypeCheckError):
        TypeChecker().check(program(cmd))


def test_widening_and_logical_calls_in_annotations() -> None:
    body = Seq(
        (
            Assign("q", x),
            Assign("d", p),
            IndexAssign("d", x, one),
            While(TRUE, (positive,), None, Skip()),
            Assert(positive),
            Assume(positive),
        )
    )
    TypeChecker().check(program(body, (positive,)))


def test_all_diagnostics_include_source_positions() -> None:
    line = Span(4, 5, 4, 6)
    result = VarDecl("x", Type.BOOL, span=line)
    body = Assign("x", Var("z", span=line), span=line)
    first = Function("f", (result,), (result,), (), (), (), body)
    second = Function("g", (), (), (), (IntLit(2, span=line),), (Var("x", span=line),), Skip())
    with pytest.raises(TypeCheckError) as error:
        TypeChecker().check(Program((first, second)))
    diagnostics = error.value.diagnostics
    assert len(diagnostics) == 5
    assert all(item.span == line for item in diagnostics)
    assert "уже объявлена" in diagnostics[0].message
    assert "параметру" in diagnostics[1].message
    assert "'z' не объявлена" in diagnostics[2].message
    assert "Строка 4, столбец 5" in str(error.value)


def test_duplicate_function_name_points_to_redeclaration() -> None:
    first = Function("f", (), (), (), (), (), Skip(), span=Span(1, 1, 2, 2))
    other = Function("g", (), (), (), (), (), Skip())
    span = Span(7, 1, 9, 2)
    second = Function("f", (VarDecl("x", Type.INT),), (), (), (), (), Skip(), span=span)
    checker = TypeChecker()
    checker.check(Program((first, other)))
    with pytest.raises(TypeCheckError) as error:
        checker.check(Program((first, other, second)))
    (diagnostic,) = error.value.diagnostics
    assert diagnostic.span == span
    assert "Строка 7" in str(diagnostic)
    assert "Функция 'f' уже объявлена" in diagnostic.message


def test_duplicate_functions_do_not_hide_body_errors() -> None:
    first = Function("f", (), (), (), (), (), Skip())
    second = Function("f", (), (), (), (), (), Assert(Var("missing")))
    with pytest.raises(TypeCheckError) as error:
        TypeChecker().check(Program((first, second, first)))
    messages = [item.message for item in error.value.diagnostics]
    assert messages.count("Функция 'f' уже объявлена") == 2
    assert "Переменная 'missing' не объявлена" in messages


def test_quantifier_does_not_change_outer_environment() -> None:
    names = {"x": Type.INT}
    inner = Quantified(Quantifier.EXISTS, "k", Type.INT, BinaryOp(Op.GT, Var("k"), x))
    infer_type(Quantified(Quantifier.FORALL, "k", Type.INT, inner), names)
    assert names == {"x": Type.INT}


def test_shared_expression_is_checked_once_per_scope() -> None:
    class CountingEnv(dict[str, Type]):
        lookups = 0

        def __contains__(self, key: object) -> bool:
            self.lookups += 1
            return super().__contains__(key)

    names = CountingEnv(a=Type.BOOL)
    expr: Expr = Var("a")
    for _ in range(12):
        expr = BinaryOp(Op.EQ, expr, expr)

    assert infer_type(expr, names) is Type.BOOL
    assert names.lookups == 1


def test_cached_type_does_not_escape_quantifier_scope() -> None:
    body = BinaryOp(Op.GT, Var("k"), one)
    quantified = Quantified(Quantifier.FORALL, "k", Type.INT, body)

    with pytest.raises(TypeCheckError, match="'k' не объявлена"):
        infer_type(BinaryOp(Op.AND, quantified, body), {})


@pytest.mark.parametrize(
    ("op", "other"),
    [(Op.ADD, BoolLit(True)), (Op.LT, BoolLit(False)), (Op.EQ, Var("p"))],
)
@pytest.mark.parametrize("reverse", [False, True])
def test_invalid_operand_and_unknown_name_are_both_reported(
    op: Op, other: BoolLit | Var, reverse: bool
) -> None:
    missing = Var("missing", span=Span(4, 12, 4, 19))
    bad = BinaryOp(op, missing, other) if reverse else BinaryOp(op, other, missing)
    with pytest.raises(TypeCheckError) as error:
        TypeChecker().check(program(Assign("r", bad)))
    diagnostics = error.value.diagnostics
    assert len(diagnostics) == 2
    assert any(item.span == missing.span and "missing" in item.message for item in diagnostics)
    assert any(f"Оператор '{op.value}'" in item.message for item in diagnostics)


def test_deep_sum() -> None:
    expr: Expr = one
    for _ in range(999):
        expr = BinaryOp(Op.ADD, expr, one)
    assert infer_type(expr, {}) is Type.INT
    TypeChecker().check(program(Assign("r", expr)))


@pytest.mark.parametrize("name", ["r", "local"])
@pytest.mark.parametrize("quantified", [False, True])
def test_requires_rejects_results_and_locals(name: str, quantified: bool) -> None:
    reference = Var(name, span=Span(2, 12, 2, 17))
    condition: Expr = BinaryOp(Op.EQ, reference, x)
    if quantified:
        condition = Quantified(Quantifier.FORALL, "k", Type.INT, condition)
    function = Function(
        "f",
        (VarDecl("x", Type.INT),),
        (VarDecl("r", Type.INT),),
        (VarDecl("local", Type.INT),),
        (condition,),
        (),
        Skip(),
    )
    with pytest.raises(TypeCheckError) as error:
        TypeChecker().check(Program((function,)))
    (diagnostic,) = error.value.diagnostics
    assert diagnostic.span == reference.span
    assert diagnostic.message == "В предусловии можно использовать только параметры функции"


def test_requires_allows_parameters_and_nested_bound_variables() -> None:
    shared = BinaryOp(Op.EQ, Var("k"), x)
    condition = Quantified(
        Quantifier.FORALL,
        "k",
        Type.INT,
        BinaryOp(
            Op.AND,
            shared,
            Quantified(Quantifier.EXISTS, "k", Type.INT, shared),
        ),
    )
    result = BinaryOp(Op.EQ, Var("r"), x)
    function = Function(
        "f",
        (VarDecl("x", Type.INT),),
        (VarDecl("r", Type.INT),),
        (),
        (condition,),
        (result,),
        Assign("r", x),
    )
    TypeChecker().check(Program((function,)))


def test_requires_does_not_hide_unknown_names_or_allow_quantifier_shadowing() -> None:
    condition = Quantified(
        Quantifier.FORALL, "r", Type.INT, BinaryOp(Op.EQ, Var("r"), Var("missing"))
    )
    function = Function("f", (), (VarDecl("r", Type.INT),), (), (condition,), (), Skip())
    with pytest.raises(TypeCheckError) as error:
        TypeChecker().check(Program((function,)))
    messages = [item.message for item in error.value.diagnostics]
    assert messages == [
        "Имя 'r' уже занято переменной функции",
        "Переменная 'missing' не объявлена",
    ]


@pytest.mark.parametrize(
    "variant",
    [
        Var("missing"),
        TRUE,
        BinaryOp(Op.DIV, one, one),
        BinaryOp(Op.AND, Var("undefined_name"), IntLit(3)),
    ],
)
def test_variant_must_resolve_names_and_have_integer_type(variant: Expr) -> None:
    with pytest.raises(TypeCheckError):
        TypeChecker().check(program(While(TRUE, (), variant, Skip())))


@pytest.mark.parametrize("variant", [x, IntLit(-1), gcd, BinaryOp(Op.SUB, x, one)])
def test_integer_variant_is_an_annotation_not_a_termination_proof(variant: Expr) -> None:
    TypeChecker().check(program(While(TRUE, (), variant, Skip())))
