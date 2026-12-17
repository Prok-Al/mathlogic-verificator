import re
from pathlib import Path

import pytest

from core.lang.models import (
    Assert,
    Assume,
    BinaryOp,
    BinaryOperator,
    Expr,
    If,
    Index,
    IndexAssign,
    IntLit,
    Seq,
    Skip,
    Span,
    Store,
    UnaryOp,
    UnaryOperator,
    Var,
    While,
)
from core.lang.printer import to_text
from core.parser.exceptions import ParseError
from core.parser.service import ParserService

LANGUAGE = Path(__file__).resolve().parents[3] / "docs" / "LANGUAGE.md"


@pytest.fixture(scope="module")
def parser() -> ParserService:
    return ParserService()


def test_language_examples(parser: ParserService) -> None:
    english, russian, derivative = re.findall(
        r"^```\n(.*?)^```", LANGUAGE.read_text(encoding="utf-8"), re.M | re.S
    )[:3]
    assert parser.parse(english) == parser.parse(russian.replace("функция нод(", "функция gcd("))
    function = parser.parse(derivative).functions[0]
    assert len(function.ensures) == 2
    assert isinstance(function.body, Seq)
    loop = function.body.commands[2]
    assert isinstance(loop, While)
    assert loop.span == Span(9, 3, 15, 4)
    assert len(loop.invariants) == 2


def expr(parser: ParserService, source: str) -> Expr:
    return parser.parse(f"function f() returns () ensures {source} {{}}").functions[0].ensures[0]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("a || b && c", "a || b && c"),
        ("a ==> b ==> c", "a ==> b ==> c"),
        ("(a ==> b) ==> c", "(a ==> b) ==> c"),
        ("-x * y", "-x * y"),
        ("!a == b", "!a == b"),
        ("x + y * z % w", "x + y * z % w"),
        (
            "∀ k: цел :: k ≤ 3 → (∃ j: цел :: j ≥ k)",
            "forall k: int :: k <= 3 ==> (exists j: int :: j >= k)",
        ),
    ],
)
def test_precedence(parser: ParserService, source: str, expected: str) -> None:
    formula = expr(parser, source)
    assert to_text(formula, unicode=False) == expected
    assert expr(parser, expected) == formula


def test_generated_store_round_trip(parser: ParserService) -> None:
    formula = Index(Store(Var("p"), IntLit(0), IntLit(1)), IntLit(0))
    assert expr(parser, to_text(formula)) == formula
    with pytest.raises(ParseError, match="3 аргумента"):
        expr(parser, "store(p, 0)")


def test_nested_if_and_empty_blocks(parser: ParserService) -> None:
    program = parser.parse(
        "function f() returns () { if (true) {} else if (false) { skip; } } "
        "функция g() возвращает () { пропуск; }"
    )
    outer_body = program.functions[0].body
    assert isinstance(outer_body, Seq)
    outer_if = outer_body.commands[0]
    assert isinstance(outer_if, If)
    assert outer_if.then_branch == Seq(())
    inner_if = outer_if.else_branch
    assert isinstance(inner_if, If)
    assert inner_if.then_branch == Seq((Skip(),))
    assert inner_if.else_branch == Skip()
    for node in (
        program,
        outer_body,
        outer_if,
        outer_if.then_branch,
        inner_if,
        inner_if.else_branch,
    ):
        assert node.span is not None


def test_identifiers_and_types(parser: ParserService) -> None:
    function = parser.parse(
        "функция пока_что(имя: полином, целое: цел) возвращает (флаг: лог, доля: рац) "
        "{ перем ёж, делитель: цел; ёж := имя[0] ост 2; }"
    ).functions[0]
    assert function.name == "пока_что"
    assert [item.name for item in function.locals] == ["ёж", "делитель"]
    assert function.body.span is not None
    assert expr(parser, "-5") == UnaryOp(UnaryOperator.NEG, IntLit(5))
    assert expr(parser, "p[i] mod 2") == BinaryOp(
        BinaryOperator.MOD, Index(Var("p"), Var("i")), IntLit(2)
    )


@pytest.mark.parametrize(
    ("source", "line", "message"),
    [
        ("function f() returns () {\n skip\n}", 3, "ожидалось ';'"),
        ("function f() returns () {\n skip;\n", 3, "конец файла"),
        ("function f() returns () {\n иначе;\n}", 2, "иначе"),
        ("function f() returns () {\n print(0);\n}", 2, "присваивание"),
        ("function f() returns ()\n ensures a < b < c {}", 2, "<"),
        ("function f() returns ()\n ensures foo(0) {}", 2, "Неизвестная функция 'foo'"),
        ("function f() returns () {\n if (true) { var x: int; }\n}", 2, "var"),
        ("function f(пока: int) returns () {}", 1, "пока"),
        ("// only a comment\n", 2, "конец файла"),
    ],
)
def test_reports_errors_in_russian(
    parser: ParserService, source: str, line: int, message: str
) -> None:
    with pytest.raises(ParseError) as error:
        parser.parse(source)
    diagnostic = error.value.diagnostics[0]
    assert diagnostic.span is not None
    assert diagnostic.span.line == line
    assert diagnostic.span.column >= 1
    assert message in diagnostic.message


def test_loop_variant_assertion_assumption_and_index_assignment(parser: ParserService) -> None:
    function = parser.parse(
        "function f() returns (p: poly) {"
        "  var i: int;"
        "  while (i > 0) variant i {"
        "    assume len(p) > 0;"
        "    p[0] := i;"
        "    assert p[0] == i;"
        "  }"
        "}"
    ).functions[0]
    assert isinstance(function.body, Seq)
    (loop,) = function.body.commands
    assert isinstance(loop, While)
    assert loop.invariants == ()
    assert loop.variant == Var("i")
    assert isinstance(loop.body, Seq)
    assert [type(command) for command in loop.body.commands] == [Assume, IndexAssign, Assert]


def test_large_nonnegative_integer_literal(parser: ParserService) -> None:
    assert expr(parser, "9" * 5_000) == IntLit(10**5_000 - 1)


def test_lexical_error_has_exact_span(parser: ParserService) -> None:
    with pytest.raises(ParseError) as error:
        parser.parse("function f() returns () {\r\n  assert @;\r\n}")
    diagnostic = error.value.diagnostics[0]
    assert diagnostic.span == Span(2, 10, 2, 11)
    assert diagnostic.message == "Недопустимый символ '@'"
