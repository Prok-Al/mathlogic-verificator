from core.lang.models import Expr


def free_vars(expr: Expr) -> frozenset[str]:
    raise NotImplementedError


def substitute(expr: Expr, name: str, replacement: Expr) -> Expr:
    """Capture-avoiding substitution ``expr[replacement / name]``."""
    raise NotImplementedError
