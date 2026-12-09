from core.lang.models import (
    Assign,
    BinaryOp,
    BinaryOperator,
    Function,
    IntLit,
    Seq,
    Span,
    Type,
    Var,
    VarDecl,
)

SPAN = Span(line=1, column=1, end_line=1, end_column=2)


def test_span_is_ignored_in_equality_and_hash() -> None:
    with_span = BinaryOp(BinaryOperator.ADD, Var("x", span=SPAN), IntLit(1), span=SPAN)
    without_span = BinaryOp(BinaryOperator.ADD, Var("x"), IntLit(1))

    assert with_span == without_span
    assert hash(with_span) == hash(without_span)


def test_nodes_can_be_dictionary_keys() -> None:
    atoms = {BinaryOp(BinaryOperator.GT, Var("x"), IntLit(0)): 1}

    assert atoms[BinaryOp(BinaryOperator.GT, Var("x", span=SPAN), IntLit(0))] == 1


def test_function_env_collects_all_declarations() -> None:
    function = Function(
        name="f",
        params=(VarDecl("a", Type.INT),),
        returns=(VarDecl("r", Type.RAT),),
        locals=(VarDecl("p", Type.POLY), VarDecl("flag", Type.BOOL)),
        requires=(),
        ensures=(),
        body=Seq((Assign("r", Var("a")),)),
    )

    assert function.env() == {
        "a": Type.INT,
        "r": Type.RAT,
        "p": Type.POLY,
        "flag": Type.BOOL,
    }
