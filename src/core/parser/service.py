from functools import cache
from pathlib import Path

from lark import Lark
from lark.exceptions import UnexpectedCharacters, UnexpectedInput, UnexpectedToken, VisitError

from core.lang.exceptions import Diagnostic
from core.lang.models import Program, Span
from core.parser.exceptions import ParseError
from core.parser.transformer import AstTransformer, token_span

EXPECTED_LABELS = {
    "_FUNCTION": "объявление функции",
    "_RETURNS": "'returns' / 'возвращает'",
    "_REQUIRES": "предусловие",
    "_ENSURES": "постусловие",
    "_VAR": "объявление переменной",
    "_IF": "команда 'if' / 'если'",
    "_WHILE": "команда 'while' / 'пока'",
    "_INVARIANT": "инвариант",
    "_VARIANT": "вариант цикла",
    "_ASSERT": "утверждение",
    "_ASSUME": "допущение",
    "_SKIP": "пустая команда",
    "_LPAR": "'('",
    "_RPAR": "')'",
    "_LBRACE": "'{'",
    "_RBRACE": "'}'",
    "_LSQB": "'['",
    "_RSQB": "']'",
    "_COMMA": "','",
    "_COLON": "':'",
    "_DOUBLE_COLON": "'::'",
    "_SEMICOLON": "';'",
    "_ASSIGN": "присваивание ':='",
    "TYPE": "тип",
    "IDENT": "имя",
    "$END": "конец файла",
}
EXPRESSION_STARTS = {"INT", "IDENT", "_TRUE", "_FALSE", "QUANTIFIER", "_LPAR", "MINUS", "NOT"}


class ParserService:
    def parse(self, source: str) -> Program:
        """Parse program source text into an AST.

        Raises:
            ParseError: If the source is not a valid program.
        """
        try:
            tree = _parser().parse(source)
            return AstTransformer().transform(tree)
        except UnexpectedInput as error:
            raise ParseError([_diagnostic(error, source)]) from None
        except VisitError as error:
            if isinstance(error.orig_exc, ParseError):
                raise error.orig_exc from None
            raise


@cache
def _parser() -> Lark:
    return Lark.open(
        str(Path(__file__).with_name("grammar.lark")),
        parser="lalr",
        lexer="basic",
        propagate_positions=True,
        maybe_placeholders=False,
    )


def _diagnostic(error: UnexpectedInput, source: str) -> Diagnostic:
    if isinstance(error, UnexpectedToken):
        token = error.token
        expected = set(error.expected)
        if token.type == "$END":
            line = source.count("\n") + 1
            column = len(source.rsplit("\n", 1)[-1]) + 1
            span = Span(line, column, line, column)
            message = "Неожиданный конец файла"
        else:
            span = token_span(token)
            message = f"Неожиданный токен {str(token)!r}"
    elif isinstance(error, UnexpectedCharacters):
        span = Span(error.line, error.column, error.line, error.column + 1)
        return Diagnostic(f"Недопустимый символ {error.char!r}", span)
    else:
        return Diagnostic("Не удалось разобрать исходный текст")

    if {"INT", "_TRUE", "_FALSE"} <= expected:
        labels = ["выражение"]
        expected -= EXPRESSION_STARTS
    else:
        labels = []
    labels.extend(label for token_type, label in EXPECTED_LABELS.items() if token_type in expected)
    if labels:
        message += f", ожидалось {', '.join(labels)}"
    return Diagnostic(message, span)
