from core.solvers.registry import SolverRegistry
from core.verifier.dependencies import create_container
from core.verifier.service import VerifierService


def test_container_builds_verifier_service() -> None:
    container = create_container()
    try:
        assert isinstance(container.get(VerifierService), VerifierService)
        assert container.get(SolverRegistry).names() == ["z3", "dpll"]
    finally:
        container.close()
