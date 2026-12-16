from decimal import Decimal
from math import gcd

import z3


def gcd_rules(function: z3.FuncDeclRef, a: z3.ArithRef, b: z3.ArithRef) -> z3.BoolRef:
    """Instantiate the Euclidean GCD rules over nonnegative operands."""
    value = function(a, b)
    nonzero_pair = z3.And(a >= 0, b >= 0, z3.Or(a > 0, b > 0))
    return z3.And(
        z3.Implies(z3.And(a >= 0, b == 0), value == a),
        z3.Implies(z3.And(a == 0, b >= 0), value == b),
        z3.Implies(z3.And(a >= 0, b > 0), value == function(b, a % b)),
        z3.Implies(nonzero_pair, value > 0),
        z3.Implies(nonzero_pair, z3.And(a % value == 0, b % value == 0)),
        z3.Implies(z3.And(a >= 0, b > 0), function(a / value, b / value) == 1),
    )


def quantified_gcd_rules(function: z3.FuncDeclRef) -> z3.QuantifierRef:
    a = z3.FreshInt("gcd_a", ctx=function.ctx)
    b = z3.FreshInt("gcd_b", ctx=function.ctx)
    return z3.ForAll([a, b], gcd_rules(function, a, b), patterns=[function(a, b)])


def missing_gcd_facts(
    model: z3.ModelRef, function: z3.FuncDeclRef, calls: set[z3.ArithRef]
) -> list[z3.BoolRef]:
    """Add ground facts for GCD applications that disagree with the candidate model.

    Once every application in a quantifier-free condition agrees, replacing the model's
    GCD interpretation with the Euclidean function preserves the counterexample.
    """
    facts = []
    for call in calls:
        a, b = (model.eval(arg, model_completion=True) for arg in call.children())
        actual = model.eval(call, model_completion=True)
        expected = gcd(int(Decimal(a.as_string())), int(Decimal(b.as_string())))
        if int(Decimal(actual.as_string())) != expected:
            facts.append(function(a, b) == z3.IntVal(Decimal(expected), ctx=function.ctx))
    return facts
