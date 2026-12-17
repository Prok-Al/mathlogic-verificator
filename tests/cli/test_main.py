from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
GCD = str(EXAMPLES / "gcd/gcd.vrf")
BROKEN = str(EXAMPLES / "gcd/gcd_broken_precondition.vrf")
runner = CliRunner()


def test_verify_gcd_and_show_smt() -> None:
    result = runner.invoke(app, ["verify", GCD, "--show-smt"])
    assert result.exit_code == 0, result.output
    assert "Доказано" in result.output
    assert "Инвариант" in result.output
    assert "(check-sat)" in result.output


def test_verify_includes_replayed_counterexample() -> None:
    result = runner.invoke(app, ["verify", BROKEN])
    assert result.exit_code == 1, result.output
    assert "Опровергнуто" in result.output
    assert "Контрпример" in result.output
    assert "a = 0, b = 0" in result.output
    assert "Строка 11" in result.output
    assert "инвариант" in result.output


def test_loop_counterexample_is_labeled_as_an_iteration_state() -> None:
    path = str(EXAMPLES / "gcd/gcd_weak_invariant.vrf")
    result = runner.invoke(app, ["verify", path])
    assert result.exit_code == 1
    assert "состояние на итерации" in result.output
    assert "недостижимо" in result.output
    assert "Итог ✘ Не доказано" in result.output


def test_dpll_unknown_has_distinct_exit_code() -> None:
    result = runner.invoke(app, ["verify", GCD, "--solver", "dpll"])
    assert result.exit_code == 2, result.output
    assert "Неизвестно" in result.output
    assert "арифметику" in result.output


def test_counterexample_display_limit_is_configurable(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("VERIFICATOR_MODEL_POLY_MAX_LEN", "2")
    path = tmp_path / "poly.vrf"
    path.write_text(
        "function f(p: poly) returns () requires len(p) == 3 ensures p[2] != 99 {}",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["verify", str(path)])
    assert result.exit_code == 1
    assert "…] (длина 3)" in result.output
    assert ", 99]" not in result.output
    assert "Нарушено постусловие" in result.output


def test_run_distinguishes_false_assumption_and_bounded_check(tmp_path: Path) -> None:
    path = tmp_path / "bounded.vrf"
    path.write_text(
        "function f(n: int) returns (r: int) { r := 1; assume exists k: int :: k > n; }",
        encoding="utf-8",
    )
    result = runner.invoke(app, ["run", str(path), "--function", "f", "--arg", "n=100"])
    assert result.exit_code == 0
    assert "Допущение не выполнено" in result.output
    assert "R = 100" in result.output
    assert "r = 1" not in result.output


def test_verify_function_selection_and_aggregate_status(tmp_path: Path) -> None:
    path = tmp_path / "multiple.vrf"
    path.write_text(
        "function good() returns () ensures true { skip; }\n"
        "function bad() returns () ensures false { skip; }",
        encoding="utf-8",
    )
    args = ["verify", str(path), "--solver", "dpll"]
    result = runner.invoke(app, [*args, "--function", "good"])
    assert result.exit_code == 0, result.output
    assert "good" in result.output
    assert "bad" not in result.output
    assert runner.invoke(app, args).exit_code == 1
    assert runner.invoke(app, [*args, "--function", "missing"]).exit_code == 3


def test_parse_error(tmp_path: Path) -> None:
    source = tmp_path / "invalid.vrf"
    source.write_text("function f(", encoding="utf-8")
    result = runner.invoke(app, ["verify", str(source)])
    assert result.exit_code == 3
    assert "Строка 1" in result.output


def test_unknown_solver_reports_available_options() -> None:
    result = runner.invoke(app, ["verify", GCD, "--solver", "missing"])
    assert result.exit_code == 3
    assert "Неизвестный решатель" in result.output
    assert "z3" in result.output
    assert "dpll" in result.output


def test_runtime_error_keeps_source_position(tmp_path: Path) -> None:
    source = tmp_path / "fault.vrf"
    source.write_text("function f() returns (r: int) {\n r := 1 div 0;\n}", encoding="utf-8")
    result = runner.invoke(app, ["run", str(source), "--function", "f"])
    assert result.exit_code == 3
    assert "Строка 2" in result.output
    assert "Деление на ноль" in result.output


@pytest.mark.parametrize(
    ("file", "args", "output", "code"),
    [
        (GCD, ["--function", "gcd", "--arg", "a=12", "--arg", "b=18"], "r = 6", 0),
        (BROKEN, ["--function", "gcd", "--arg", "a=0", "--arg", "b=0"], "Строка 11", 1),
        (
            str(EXAMPLES / "derivative/derivative.vrf"),
            ["--function", "derivative", "--arg", "p=[5, 3, 0, 2]"],
            "d = [3, 0, 6]",
            0,
        ),
        (
            str(EXAMPLES / "simplify/simplify.vrf"),
            ["--function", "simplify", "--arg", "n=-12", "--arg", "m=18"],
            "rn = -2, rm = 3",
            0,
        ),
    ],
)
def test_run(file: str, args: list[str], output: str, code: int) -> None:
    result = runner.invoke(app, ["run", file, *args])
    assert result.exit_code == code, result.output
    assert output in result.output


@pytest.mark.parametrize(
    ("args", "message"),
    [
        (["--arg", "a"], "имя=значение"),
        (["--arg", "a=1", "--arg", "a=2"], "несколько раз"),
        (["--arg", "b=3"], "Не задано"),
        (["--arg", "a=2.5", "--arg", "b=4"], "целое число"),
    ],
)
def test_invalid_run_arguments(args: list[str], message: str) -> None:
    result = runner.invoke(app, ["run", GCD, "--function", "gcd", *args])
    assert result.exit_code == 3
    assert message in result.output


def test_examples_rejects_wrong_condition_even_when_status_matches(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "bad.vrf").write_text(Path(BROKEN).read_text(encoding="utf-8"), encoding="utf-8")
    (tmp_path / "expected.toml").write_text(
        '[[example]]\nid = "bad"\nfile = "bad.vrf"\nexpected = "failed"\n'
        'failing = ["gcd/loop@10/exit"]\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("VERIFICATOR_EXAMPLES_DIR", str(tmp_path))
    result = runner.invoke(app, ["examples"])
    assert result.exit_code == 1, result.output
    assert "gcd/entry" in result.output
    assert "gcd/loop@10/exit" in result.output
