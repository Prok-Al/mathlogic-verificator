from pathlib import Path

import pytest
from typer.testing import CliRunner

from cli.main import app


def test_malformed_catalog_prints_diagnostic(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "expected.toml").write_text("example = [1]\n", encoding="utf-8")
    monkeypatch.setenv("VERIFICATOR_EXAMPLES_DIR", str(tmp_path))
    result = CliRunner().invoke(app, ["examples"])
    assert result.exit_code == 3
    assert "ожидалась таблица примера" in result.output
    assert "TypeError" not in result.output
