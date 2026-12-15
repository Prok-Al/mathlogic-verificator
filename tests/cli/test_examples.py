import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from typer.main import get_command

from cli.main import app

ROOT = Path(__file__).resolve().parents[2]
EXAMPLES = ROOT / "examples"

pytestmark = pytest.mark.skipif(
    "examples" not in get_command(app).commands,
    reason="The CLI does not yet register the examples command",
)


def _run_examples(directory: Path) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        [sys.executable, "-m", "cli.main", "examples"],
        cwd=ROOT,
        env={**os.environ, "VERIFICATOR_EXAMPLES_DIR": str(directory)},
        capture_output=True,
        text=True,
        timeout=180,
        check=False,
    )


def test_examples_match_catalog() -> None:
    result = _run_examples(EXAMPLES)
    assert result.returncode == 0, result.stdout + result.stderr
    assert result.stdout.strip()


def test_examples_reject_wrong_verdict(tmp_path: Path) -> None:
    shutil.copyfile(EXAMPLES / "gcd/gcd.vrf", tmp_path / "gcd.vrf")
    (tmp_path / "expected.toml").write_text(
        '[[example]]\nid = "gcd"\nfile = "gcd.vrf"\ntitle = "gcd"\nexpected = "failed"\n',
        encoding="utf-8",
    )

    result = _run_examples(tmp_path)
    assert result.returncode == 1, result.stdout + result.stderr
    assert "gcd" in result.stdout.lower(), result.stdout + result.stderr
