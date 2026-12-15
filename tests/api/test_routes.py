from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from core.verifier.service import VerifierService
from shared.config import Settings


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    (tmp_path / "demo.vrf").write_text("// demo", encoding="utf-8")
    (tmp_path / "expected.toml").write_text(
        '[[example]]\nid = "demo"\nfile = "demo.vrf"\ntitle = "Демо"\nexpected = "proved"\n',
        encoding="utf-8",
    )
    monkeypatch.setenv("VERIFICATOR_EXAMPLES_DIR", str(tmp_path))
    settings = Settings(examples_dir=tmp_path, frontend_dist=tmp_path / "no-frontend")
    with TestClient(create_app(settings=settings)) as test_client:
        yield test_client


def test_health(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok"}


def test_examples_list_and_detail(client: TestClient) -> None:
    summaries = client.get("/api/examples").json()
    detail = client.get("/api/examples/demo").json()

    assert summaries == [
        {"id": "demo", "title": "Демо", "description": "", "expected": "proved"},
    ]
    assert detail["source"] == "// demo"


def test_missing_example_is_404(client: TestClient) -> None:
    assert client.get("/api/examples/missing").status_code == 404


def test_unknown_solver_is_rejected(client: TestClient) -> None:
    response = client.post("/api/verify", json={"source": "", "solver": "cvc5"})

    assert response.status_code == 422


def test_unavailable_module_returns_diagnostic(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(*_args: object) -> None:
        raise NotImplementedError

    monkeypatch.setattr(VerifierService, "verify", unavailable)
    response = client.post("/api/verify", json={"source": "", "solver": "z3"})

    assert response.status_code == 501
    assert "недоступна" in response.json()["detail"]
