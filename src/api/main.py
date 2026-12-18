from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

import uvicorn
from dishka import AsyncContainer
from dishka.integrations.fastapi import setup_dishka
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from api.routes import router
from core.lang.exceptions import VerificatorError
from core.library.exceptions import ExampleCatalogError, ExampleNotFoundError
from core.verifier.dependencies import create_async_container
from shared.config import Settings, get_settings


def create_app(
    container: AsyncContainer | None = None,
    settings: Settings | None = None,
) -> FastAPI:
    resolved_settings = settings or get_settings()
    resolved_container = container or create_async_container(resolved_settings)

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        await resolved_container.close()

    app = FastAPI(title="mathlogic-verificator", lifespan=lifespan)
    app.include_router(router)
    app.add_exception_handler(ExampleNotFoundError, _not_found_handler)
    app.add_exception_handler(ExampleCatalogError, _bad_request_handler)
    app.add_exception_handler(VerificatorError, _bad_request_handler)
    app.add_exception_handler(NotImplementedError, _unavailable_handler)
    setup_dishka(resolved_container, app)
    if resolved_settings.frontend_dist.is_dir():
        app.mount(
            "/",
            StaticFiles(directory=resolved_settings.frontend_dist, html=True),
            name="frontend",
        )
    return app


async def _not_found_handler(_: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(error)})


async def _bad_request_handler(_: Request, error: Exception) -> JSONResponse:
    return JSONResponse(status_code=400, content={"detail": str(error)})


async def _unavailable_handler(request: Request, error: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=501,
        content={"detail": "Эта операция пока недоступна. Модули ядра ещё не подключены."},
    )


def main() -> None:
    settings = get_settings()
    uvicorn.run(create_app(settings=settings), host=settings.api_host, port=settings.api_port)


if __name__ == "__main__":
    main()
