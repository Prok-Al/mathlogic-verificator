import asyncio

from core.solvers.registry import SolverRegistry
from core.verifier.dependencies import create_async_container, create_container
from core.verifier.service import VerifierService
from shared.config import Settings


def test_container_builds_verifier_service() -> None:
    container = create_container()
    try:
        assert isinstance(container.get(VerifierService), VerifierService)
        assert container.get(SolverRegistry).names() == ["z3", "dpll"]
    finally:
        container.close()


def test_sync_container_preserves_explicit_settings_identity() -> None:
    settings = Settings(interpreter_max_steps=1)
    with create_container(settings) as container:
        assert container.get(Settings) is settings


def test_async_container_preserves_explicit_settings_identity() -> None:
    async def check() -> None:
        settings = Settings(interpreter_max_steps=1)
        async with create_async_container(settings) as container:
            assert await container.get(Settings) is settings

    asyncio.run(check())
