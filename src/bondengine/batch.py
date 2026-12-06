"""High-throughput batch API: serial or multiprocess, order-preserving, bit-identical."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date
from multiprocessing import Pool
from typing import Optional

from .bond import Bond
from .pricing import analytics, compile_bond, yield_from_compiled


@dataclass(frozen=True)
class Request:
    bond: Bond
    settle: date
    yld: Optional[float] = None      # price from yield, or
    clean: Optional[float] = None    # yield from price


def price_one(r: Request) -> tuple:
    """-> (yield, clean, dirty, accrued, mod_dur, convexity, dv01); NaN-free or raises."""
    cb = compile_bond(r.bond, r.settle)
    if (r.yld is None) == (r.clean is None):
        raise ValueError("exactly one of yld / clean must be given")
    y = r.yld if r.yld is not None else yield_from_compiled(cb, r.clean)
    a = analytics(cb, y)
    return (y, a.clean, a.dirty, a.accrued, a.modified, a.convexity, a.dv01)


def price_many(reqs: list, workers: int = 1, chunk: int = 2048) -> list:
    if workers <= 1 or len(reqs) < 2 * chunk:
        return [price_one(r) for r in reqs]
    with Pool(workers) as pool:
        return pool.map(price_one, reqs, chunksize=chunk)   # map preserves order
