"""Seeded synthetic market generator (used for benchmarks / out-of-sample tests)."""
from __future__ import annotations
import random
from datetime import date, timedelta

from .bond import Bond
from .batch import Request
from .calendar import BusinessDayConvention, Calendar
from .daycount import DayCount
from .pricing import analytics, compile_bond

HOLIDAYS = frozenset(date(y, m, d) for y in range(2020, 2060) for m, d in ((1, 1), (12, 25)))
CAL = Calendar(HOLIDAYS)


def random_requests(n: int, seed: int = 42, price_mode: bool = False) -> list:
    rng = random.Random(seed)
    dcs = list(DayCount)
    bdcs = list(BusinessDayConvention)
    out = []
    while len(out) < n:
        issue = date(2018, 1, 1) + timedelta(days=rng.randrange(0, 3000))
        maturity = issue + timedelta(days=rng.randrange(400, 365 * 30))
        settle = issue + timedelta(days=rng.randrange(0, (maturity - issue).days - 1))
        b = Bond(issue, maturity, round(rng.uniform(0.0, 0.14), 4), rng.choice((1, 2, 4, 12)),
                 rng.choice(dcs), 100.0, 100.0, rng.choice(bdcs), CAL, rng.random() < 0.5)
        y = rng.uniform(0.0, 0.18)
        if price_mode:   # feasible quote: derived from a hidden yield (arbitrary prices can be unreachable)
            out.append(Request(b, settle, clean=analytics(compile_bond(b, settle), y).clean))
        else:
            out.append(Request(b, settle, yld=y))
    return out


def tick_stream(universe: int, ticks: int, seed: int = 11) -> list:
    """Production-like load: a static bond universe repriced on many market-data ticks."""
    rng = random.Random(seed)
    base = random_requests(universe, seed)
    return [Request(b.bond, b.settle, yld=rng.uniform(0.0, 0.18))
            for _ in range(ticks) for b in base]
