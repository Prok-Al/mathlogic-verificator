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


def test_quantifier_in_assignment_is_rejected_by_both_endpoints(client: TestClient) -> None:
    source = "function f(n: int) returns (r: bool) ensures r { r := exists k: int :: k > n; }"
    verify = client.post("/api/verify", json={"source": source, "solver": "z3"}).json()
    run = client.post(
        "/api/run", json={"source": source, "function": "f", "inputs": {"n": "100"}}
    ).json()
    assert verify["functions"] == []
    assert verify["errors"] == run["errors"]
    assert "только в аннотациях" in run["errors"][0]["message"]


def test_bounded_run_and_counterexample_explain_the_range(client: TestClient) -> None:
    source = "function f(n: int) returns () requires n == 100 ensures forall k: int :: k <= n {}"
    verify = client.post("/api/verify", json={"source": source, "solver": "z3"}).json()
    entry = verify["functions"][0]["conditions"][0]
    assert entry["status"] == "failed"
    run = client.post(
        "/api/run",
        json={"source": source, "function": "f", "inputs": entry["explanation"]["inputs"]},
    ).json()
    assert run["violation"] is None
    assert "R = 100" in run["quantifier_notice"]
    assert run["quantifier_notice"] in entry["explanation"]["message"]


def test_replay_limit_preserves_verdict() -> None:
    source = "function f(n: int) returns () requires n == 1000 ensures forall k: int :: k <= n {}"
    with TestClient(create_app(settings=Settings(quantifier_max_iterations=10))) as client:
        verify = client.post("/api/verify", json={"source": source, "solver": "z3"}).json()
    entry = verify["functions"][0]["conditions"][0]
    assert entry["status"] == "failed"
    assert entry["counterexample"] == {"n": "1000"}
    assert "лимит перебора кванторов (10)" in entry["explanation"]["message"]
    assert "R = 1000" in entry["explanation"]["message"]


def test_false_assumption_does_not_return_partial_outputs(client: TestClient) -> None:
    source = "function f() returns (r: int) ensures r == 1 { r := 0; assume false; r := 1; }"
    run = client.post("/api/run", json={"source": source, "function": "f", "inputs": {}}).json()
    assert run["errors"] == []
    assert run["violation"] is None
    assert run["outputs"] == {}
    assert run["steps"] == 2
    assert "assume" in run["stop_reason"]
    assert run["quantifier_notice"] is None


def test_large_integer_survives_solver_report_and_replay(client: TestClient) -> None:
    digits = "1" + "0" * 4500
    source = f"function f(x: int) returns (r: int) ensures r != {digits} {{ r := x; }}"
    verify = client.post("/api/verify", json={"source": source, "solver": "z3"}).json()
    entry = verify["functions"][0]["conditions"][0]
    assert digits in entry["formula"]
    assert entry["counterexample"]["x"] == digits
    assert entry["explanation"]["outputs"] == {"r": digits}
    run = client.post(
        "/api/run", json={"source": source, "function": "f", "inputs": {"x": digits}}
    ).json()
    assert run["violation"]["kind"] == "ensures"
    assert run["outputs"] == {"r": digits}


def test_polynomial_preview_preserves_replay_inputs(client: TestClient) -> None:
    source = "function f(p: poly) returns () requires len(p) == 17 ensures p[16] != 7 {}"
    verify = client.post("/api/verify", json={"source": source, "solver": "z3"}).json()
    entry = verify["functions"][0]["conditions"][0]
    assert entry["counterexample_previews"]["p"].endswith("…] (длина 17)")
    inputs = entry["explanation"]["inputs"]
    assert inputs["p"] == entry["counterexample"]["p"]
    assert inputs["p"].endswith(", 7]")
    run = client.post("/api/run", json={"source": source, "function": "f", "inputs": inputs}).json()
    assert run["violation"]["kind"] == "ensures"


def test_unavailable_module_returns_diagnostic(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    def unavailable(*_args: object) -> None:
        raise NotImplementedError

    monkeypatch.setattr(VerifierService, "verify", unavailable)
    response = client.post("/api/verify", json={"source": "", "solver": "z3"})

    assert response.status_code == 501
    assert "недоступна" in response.json()["detail"]


@pytest.mark.parametrize(
    "source",
    [
        "function f(x: int) returns (r: int) requires r == x*x ensures r == x*x { skip; }",
        "function f(x: int) returns (r: int) "
        "requires t == 5 ensures r == 5 { var t: int; r := t; }",
    ],
)
def test_requires_non_parameters_are_rejected_by_both_endpoints(
    client: TestClient, source: str
) -> None:
    verification = client.post("/api/verify", json={"source": source}).json()
    execution = client.post(
        "/api/run", json={"source": source, "function": "f", "inputs": {"x": "0"}}
    ).json()
    assert verification["functions"] == []
    assert verification["errors"] == execution["errors"]
    assert "только параметры функции" in verification["errors"][0]["message"]


@pytest.mark.parametrize("endpoint", ["verify", "run"])
@pytest.mark.parametrize(
    ("block", "depth"),
    [("if (true) {", 600), ("while (false) invariant true {", 400)],
)
def test_deep_program_returns_diagnostic_instead_of_server_error(
    client: TestClient, endpoint: str, block: str, depth: int
) -> None:
    source = "function f() returns () {" + block * depth + "skip;" + "}" * depth + "}"
    payload = {"source": source}
    if endpoint == "run":
        payload["function"] = "f"

    response = client.post(f"/api/{endpoint}", json=payload)

    assert response.status_code == 200
    report = response.json()
    if endpoint == "run" and block.startswith("while"):
        assert report["errors"] == []
        assert report["steps"] == 1
    else:
        assert len(report["errors"]) == 1
        assert "глубина вложенности" in report["errors"][0]["message"]
        assert report["errors"][0]["span"] is None
        if endpoint == "verify":
            assert report["functions"] == []
        else:
            assert report["outputs"] == {}
            assert report["violation"] is None
            assert report["steps"] == 0
