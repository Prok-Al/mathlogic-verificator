from fastapi.testclient import TestClient

from api.main import create_app


def test_invalid_variant_is_rejected_by_verify_and_run() -> None:
    source = "function f() returns () { while (false) variant undefined_name && 3 { skip; } }"
    with TestClient(create_app()) as client:
        verification = client.post("/api/verify", json={"source": source}).json()
        execution = client.post("/api/run", json={"source": source, "function": "f"}).json()
    assert verification["functions"] == []
    assert verification["errors"] == execution["errors"]
    messages = [item["message"] for item in verification["errors"]]
    assert "Переменная 'undefined_name' не объявлена" in messages
    assert "Ожидался тип bool, получен int" in messages
    assert "Ожидался тип int, получен bool" in messages
