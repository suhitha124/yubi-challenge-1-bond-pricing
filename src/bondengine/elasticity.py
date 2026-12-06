"""Price elasticity.

1. Demand elasticity: log-log OLS  ln Q = a + e ln P  over observed (price, quantity)
   fills/orders, with standard error and R^2.
2. Price-yield elasticity: d ln P / d ln y = -ModDur * y  (how price reacts to yield).
"""
from __future__ import annotations
from dataclasses import dataclass
from math import log, sqrt


@dataclass(frozen=True)
class ElasticityFit:
    elasticity: float
    intercept: float
    stderr: float
    r2: float
    n: int

    def revenue_signal(self) -> str:
        """Lowering price raises revenue iff |e| > 1 (elastic)."""
        a = abs(self.elasticity)
        return "elastic: cut price" if a > 1 else ("inelastic: raise price" if a < 1 else "unit elastic")


def estimate_elasticity(prices, quantities) -> ElasticityFit:
    if len(prices) != len(quantities) or len(prices) < 3:
        raise ValueError("need >= 3 paired observations")
    if min(prices) <= 0 or min(quantities) <= 0:
        raise ValueError("prices and quantities must be positive")
    x = [log(p) for p in prices]
    y = [log(q) for q in quantities]
    n = len(x)
    mx, my = sum(x) / n, sum(y) / n
    sxx = sum((a - mx) ** 2 for a in x)
    if sxx == 0:
        raise ValueError("no price variation")
    sxy = sum((a - mx) * (b - my) for a, b in zip(x, y))
    e = sxy / sxx
    a0 = my - e * mx
    sse = sum((b - (a0 + e * a)) ** 2 for a, b in zip(x, y))
    sst = sum((b - my) ** 2 for b in y)
    return ElasticityFit(e, a0, sqrt(sse / (n - 2) / sxx), 1.0 - sse / sst if sst else 1.0, n)


def demand(price: float, p0: float, q0: float, e: float) -> float:
    return q0 * (price / p0) ** e


def price_yield_elasticity(modified_duration: float, y: float) -> float:
    return -modified_duration * y
