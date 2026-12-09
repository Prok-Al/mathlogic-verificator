from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter
from starlette.concurrency import run_in_threadpool

from api.schemas import ExampleDetail, ExampleSummary, RunRequest, VerifyRequest
from core.library.repository import ProgramRepository
from core.verifier.schemas import RunReport, VerificationReport
from core.verifier.service import VerifierService

router = APIRouter(prefix="/api", route_class=DishkaRoute)


@router.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/examples")
async def list_examples(repository: FromDishka[ProgramRepository]) -> list[ExampleSummary]:
    return [ExampleSummary.from_domain(example) for example in repository.list_all()]


@router.get("/examples/{example_id}")
async def get_example(
    example_id: str,
    repository: FromDishka[ProgramRepository],
) -> ExampleDetail:
    return ExampleDetail.from_domain(repository.get(example_id))


@router.post("/verify")
async def verify(
    request: VerifyRequest,
    service: FromDishka[VerifierService],
) -> VerificationReport:
    return await run_in_threadpool(service.verify, request.source, request.solver)


@router.post("/run")
async def run(request: RunRequest, service: FromDishka[VerifierService]) -> RunReport:
    return await run_in_threadpool(service.run, request.source, request.function, request.inputs)
