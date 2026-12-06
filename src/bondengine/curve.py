"""Zero curve (continuous compounding), linear interpolation on zero rates, flat extrapolation."""
from __future__ import annotations
from bisect import bisect_left
from dataclasses import dataclass
from math import exp


@dataclass(frozen=True)
class Curve:
    times: tuple          # year fractions, strictly increasing, > 0
    zeros: tuple          # continuously-compounded zero rates

    def __post_init__(self):
        if len(self.times) != len(self.zeros) or not self.times:
            raise ValueError("times/zeros must be same non-zero length")
        if any(b <= a for a, b in zip(self.times, self.times[1:])) or self.times[0] <= 0:
            raise ValueError("times must be positive and strictly increasing")

    def zero(self, t: float) -> float:
        ts, zs = self.times, self.zeros
        if t <= ts[0]:
            return zs[0]
        if t >= ts[-1]:
            return zs[-1]
        i = bisect_left(ts, t)
        w = (t - ts[i - 1]) / (ts[i] - ts[i - 1])
        return zs[i - 1] + w * (zs[i] - zs[i - 1])

    def df(self, t: float, spread: float = 0.0) -> float:
        return exp(-(self.zero(t) + spread) * t) if t > 0 else 1.0
