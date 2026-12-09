from core.lang.models import Type
from core.solvers.models import Value


def parse_value(text: str, type: Type) -> Value:
    """Parse user input into a runtime value of the given type.

    Raises:
        ValueError: With a user-facing message if the text is not a valid value.
    """
    raise NotImplementedError


def format_value(value: Value) -> str:
    raise NotImplementedError
