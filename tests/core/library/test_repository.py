from pathlib import Path

import pytest

from core.library.exceptions import ExampleCatalogError, ExampleNotFoundError
from core.library.models import ExpectedVerdict
from core.library.repository import ProgramRepository

CATALOG = """
[[example]]
id = "gcd"
file = "gcd/gcd.vrf"
title = "НОД"
description = "Алгоритм Евклида"
expected = "proved"

[[example]]
id = "gcd-broken"
file = "gcd/gcd_broken.vrf"
expected = "failed"
failing = ["gcd/entry"]
"""


@pytest.fixture
def examples_dir(tmp_path: Path) -> Path:
    (tmp_path / "gcd").mkdir()
    (tmp_path / "gcd" / "gcd.vrf").write_text("// gcd", encoding="utf-8")
    (tmp_path / "gcd" / "gcd_broken.vrf").write_text("// broken", encoding="utf-8")
    (tmp_path / "expected.toml").write_text(CATALOG, encoding="utf-8")
    return tmp_path


def test_list_all_reads_catalog_and_sources(examples_dir: Path) -> None:
    examples = ProgramRepository(examples_dir).list_all()

    assert [example.id for example in examples] == ["gcd", "gcd-broken"]
    assert examples[0].source == "// gcd"
    assert examples[0].expected is ExpectedVerdict.PROVED
    assert examples[1].title == "gcd-broken"
    assert examples[1].failing == ("gcd/entry",)


def test_get_returns_example_by_id(examples_dir: Path) -> None:
    assert ProgramRepository(examples_dir).get("gcd-broken").source == "// broken"


def test_get_unknown_example_raises(examples_dir: Path) -> None:
    with pytest.raises(ExampleNotFoundError):
        ProgramRepository(examples_dir).get("missing")


def test_missing_catalog_means_empty_library(tmp_path: Path) -> None:
    assert ProgramRepository(tmp_path).list_all() == []


def test_missing_source_file_is_reported(tmp_path: Path) -> None:
    (tmp_path / "expected.toml").write_text(
        '[[example]]\nid = "x"\nfile = "x.vrf"\nexpected = "proved"\n',
        encoding="utf-8",
    )

    with pytest.raises(ExampleCatalogError):
        ProgramRepository(tmp_path).list_all()
