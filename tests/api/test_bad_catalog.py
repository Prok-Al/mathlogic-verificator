from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api.main import create_app
from shared.config import Settings


@pytest.mark.parametrize("endpoint", ["/api/examples", "/api/examples/x"])
def test_malformed_catalog_returns_russian_diagnostic(tmp_path: Path, endpoint: str) -> None:
    (tmp_path / "expected.toml").write_text("example = [1]\n", encoding="utf-8")
    with TestClient(create_app(settings=Settings(examples_dir=tmp_path))) as client:
        response = client.get(endpoint)
    assert response.status_code == 400
    assert "запись 1: ожидалась таблица примера" in response.json()["detail"]
