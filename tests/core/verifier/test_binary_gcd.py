import pytest

from core.verifier.dependencies import create_container
from core.verifier.service import VerifierService

BINARY_GCD = """
function binary_gcd(a: int, b: int) returns (r: int)
  requires a >= 0 && b >= 0 && (a > 0 || b > 0)
  ensures r > 0 && r == gcd(a, b)
{
  var x, y, k: int;
  x := a;
  y := b;
  k := 1;
  while (x > 0 && y > 0)
    invariant x >= 0 && y >= 0 && (x > 0 || y > 0)
    invariant k > 0 && k * gcd(x, y) == gcd(a, b)
    variant x + y
  {
    if (x % 2 == 0) {
      x := x div 2;
      if (y % 2 == 0) {
        y := y div 2;
        k := k * 2;
      }
    } else {
      if (y % 2 == 0) {
        y := y div 2;
      } else {
        if (x >= y) {
          x := (x - y) div 2;
        } else {
          y := (y - x) div 2;
        }
      }
    }
  }
  r := k * (x + y);
}
"""


@pytest.mark.parametrize(
    "source",
    [
        BINARY_GCD,
        BINARY_GCD.replace("(x - y) div 2", "x mod y").replace("(y - x) div 2", "y mod x"),
    ],
    ids=["binary", "hybrid"],
)
def test_binary_gcd_preserves_scaled_gcd(source: str) -> None:
    with create_container() as container:
        report = container.get(VerifierService).verify(source, "z3")
    assert not report.errors
    (function,) = report.functions
    assert [condition.status for condition in function.conditions] == ["proved"] * 3


def test_halving_two_even_operands_requires_a_factor_of_two() -> None:
    source = """
    function broken_step(x: int, y: int) returns (r: int)
      requires x == 6 && y == 10
      ensures gcd(r, y div 2) == gcd(x, y)
    {
      r := x div 2;
    }
    """
    with create_container() as container:
        report = container.get(VerifierService).verify(source, "z3")
    assert not report.errors
    (function,) = report.functions
    assert function.status == "failed"
