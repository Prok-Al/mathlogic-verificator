from core.lang.models import Function
from core.vc.models import VerificationCondition
from core.wp.service import WpCalculator


class VcGenerator:
    def __init__(self, wp_calculator: WpCalculator) -> None:
        self._wp_calculator = wp_calculator

    def generate(self, function: Function) -> list[VerificationCondition]:
        raise NotImplementedError
