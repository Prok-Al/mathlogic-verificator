import tomllib
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import create_app

EXAMPLES = Path(__file__).resolve().parents[2] / "examples"
CATALOG = tomllib.loads((EXAMPLES / "expected.toml").read_text(encoding="utf-8"))["example"]


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("VERIFICATOR_EXAMPLES_DIR", str(EXAMPLES))
    with TestClient(create_app()) as test_client:
        yield test_client


def test_menu_lists_every_program_once(client: TestClient) -> None:
    files = sorted(path.relative_to(EXAMPLES).as_posix() for path in EXAMPLES.rglob("*.vrf"))
    assert files
    assert sorted(item["file"] for item in CATALOG) == files
    assert len({item["id"] for item in CATALOG}) == len(CATALOG)

    response = client.get("/api/examples")
    assert response.status_code == 200
    assert response.json() == [
        {
            "id": item["id"],
            "title": item["title"],
            "description": item.get("description", ""),
            "expected": item["expected"],
        }
        for item in CATALOG
    ]


@pytest.mark.parametrize("item", CATALOG, ids=[item["id"] for item in CATALOG])
def test_open_example_returns_source_and_expectations(
    client: TestClient, item: dict[str, object]
) -> None:
    response = client.get(f"/api/examples/{item['id']}")
    assert response.status_code == 200
    source = (EXAMPLES / str(item["file"])).read_text(encoding="utf-8")
    assert source.strip()
    assert response.json() == {
        "description": "",
        "failing": [],
        **item,
        "source": source,
    }
