from dishka import (
    AsyncContainer,
    Container,
    Provider,
    Scope,
    from_context,
    make_async_container,
    make_container,
    provide,
)

from core.interpreter.service import Interpreter
from core.library.repository import ProgramRepository
from core.parser.service import ParserService
from core.solvers.dpll.service import DpllSolver
from core.solvers.registry import SolverRegistry
from core.solvers.z3.service import Z3Solver
from core.typecheck.service import TypeChecker
from core.vc.service import VcGenerator
from core.verifier.service import VerifierService
from core.wp.service import WpCalculator
from shared.config import Settings


class CoreProvider(Provider):
    scope = Scope.APP

    parser = provide(ParserService)
    type_checker = provide(TypeChecker)
    wp_calculator = provide(WpCalculator)
    vc_generator = provide(VcGenerator)
    dpll_solver = provide(DpllSolver)
    verifier = provide(VerifierService)

    settings = from_context(provides=Settings, scope=Scope.APP)

    @provide
    def z3_solver(self, settings: Settings) -> Z3Solver:
        return Z3Solver(
            timeout_ms=settings.z3_timeout_ms,
            poly_max_len=settings.model_poly_max_len,
        )

    @provide
    def solvers(self, z3_solver: Z3Solver, dpll_solver: DpllSolver) -> SolverRegistry:
        return SolverRegistry([z3_solver, dpll_solver])

    @provide
    def interpreter(self, settings: Settings) -> Interpreter:
        return Interpreter(
            max_steps=settings.interpreter_max_steps,
            quantifier_range=settings.quantifier_check_range,
            quantifier_max_iterations=settings.quantifier_max_iterations,
        )

    @provide
    def repository(self, settings: Settings) -> ProgramRepository:
        return ProgramRepository(settings.examples_dir)


def create_container(settings: Settings | None = None) -> Container:
    return make_container(CoreProvider(), context={Settings: settings or Settings()})


def create_async_container(settings: Settings | None = None) -> AsyncContainer:
    return make_async_container(CoreProvider(), context={Settings: settings or Settings()})
