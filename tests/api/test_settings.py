from pathlib import Path

from fastapi.testclient import TestClient

from api.main import create_app
from shared.config import Settings

SOURCE = "function f() returns (r: int) { r := 0; r := 1; }"


def test_explicit_settings_control_catalog_and_interpreter(tmp_path: Path) -> None:
    (tmp_path / "only.vrf").write_text("function f() returns () {}", encoding="utf-8")
    (tmp_path / "expected.toml").write_text(
        '[[example]]\nid="only"\nfile="only.vrf"\nexpected="proved"\n',
        encoding="utf-8",
    )
    settings = Settings(examples_dir=tmp_path, interpreter_max_steps=1)
    with TestClient(create_app(settings=settings)) as client:
        assert [item["id"] for item in client.get("/api/examples").json()] == ["only"]
        run = client.post("/api/run", json={"source": SOURCE, "function": "f"}).json()
    assert run["outputs"] == {}
    assert "Превышен лимит шагов (1)" in run["errors"][0]["message"]


def test_separate_apps_do_not_share_core_settings() -> None:
    with (
        TestClient(create_app(settings=Settings(interpreter_max_steps=1))) as limited,
        TestClient(create_app(settings=Settings(interpreter_max_steps=2))) as other,
    ):
        request = {"source": SOURCE, "function": "f"}
        assert limited.post("/api/run", json=request).json()["errors"]
        result = other.post("/api/run", json=request).json()
        assert result["errors"] == []
        assert result["steps"] == 2
        assert result["outputs"] == {"r": "1"}
