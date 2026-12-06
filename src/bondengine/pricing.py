"""Pricing, accrued interest, yield solving, risk analytics.

Yield convention (street / ISMA-style, matches Excel PRICE/YIELD for regular periods):

    Dirty = sum_k CF_k / (1 + y/f)^(w + k),  k = 0..n-1
    w     = 1 - accrued_fraction   (fraction of the current period still to run)
    Clean = Dirty - Accrued,   Accrued = CF_coupon_current * accrued_fraction

Accrual timing uses the unadjusted schedule (market convention); business-day
adjusted pay dates are used only for curve discounting.
"""
from __future__ import annotations
from dataclasses import dataclass
from functools import lru_cache
from datetime import date

from .bond import Bond
from .daycount import year_fraction
from .curve import Curve


@dataclass(frozen=True)
class CompiledBond:
    """Settlement-specific cash-flow arrays. Compile once, price at many yields."""
    freq: int
    cfs: tuple
    exps: tuple            # fractional periods from settlement to each cash flow
    accrued: float
    pay_times: tuple       # ACT/365F years from settlement to adjusted pay dates
    coupon_rate: float
    face: float


@lru_cache(maxsize=16384)
def compile_bond(bond: Bond, settle: date) -> CompiledBond:
    """Pure function of (bond, settle) -> safe to memoise; immutable result."""
    sched = bond.schedule()
    if settle >= sched[-1].end:
        raise ValueError("settlement on/after maturity")
    if settle < bond.issue:
        raise ValueError("settlement before issue")
    j = next(i for i, p in enumerate(sched) if p.end > settle)
    p = sched[j]
    dc, f = bond.day_count, bond.freq
    full = year_fraction(dc, p.start, p.end, p.ref_start, p.ref_end, f)
    part = year_fraction(dc, p.start, settle, p.ref_start, p.ref_end, f)
    frac = part / full
    cfs, exps, pts = [], [], []
    for i in range(j, len(sched)):
        q = sched[i]
        cf = bond.coupon_amount(q)
        if i == len(sched) - 1:
            cf += bond.face * bond.redemption / 100.0
        cfs.append(cf)
        exps.append((1.0 - frac) + (i - j))
        pts.append((q.pay_date - settle).days / 365.0)
    return CompiledBond(f, tuple(cfs), tuple(exps), bond.coupon_amount(p) * frac,
                        tuple(pts), bond.coupon, bond.face)


def dirty_from_yield(cb: CompiledBond, y: float) -> float:
    base = 1.0 + y / cb.freq
    if base <= 0:
        raise ValueError("yield <= -freq")
    return sum(c * base ** -e for c, e in zip(cb.cfs, cb.exps))


def _dirty_or_inf(cb: CompiledBond, y: float) -> float:
    try:
        return dirty_from_yield(cb, y)
    except OverflowError:       # deep-negative yields on long bonds: price is effectively +inf
        return float("inf")


@dataclass(frozen=True)
class Analytics:
    clean: float
    dirty: float
    accrued: float
    macaulay: float
    modified: float
    convexity: float
    dv01: float            # price change per +1bp, per `face`


def analytics(cb: CompiledBond, y: float) -> Analytics:
    f = cb.freq
    base = 1.0 + y / f
    pvs = [c * base ** -e for c, e in zip(cb.cfs, cb.exps)]
    dirty = sum(pvs)
    mac = sum(pv * e / f for pv, e in zip(pvs, cb.exps)) / dirty
    mod = mac / base
    conv = sum(pv * e * (e + 1) for pv, e in zip(pvs, cb.exps)) / (f * f * base * base * dirty)
    return Analytics(dirty - cb.accrued, dirty, cb.accrued, mac, mod, conv, mod * dirty * 1e-4)


def price_from_yield(bond: Bond, settle: date, y: float) -> Analytics:
    return analytics(compile_bond(bond, settle), y)


def yield_from_price(bond: Bond, settle: date, clean: float, tol: float = 1e-13) -> float:
    return yield_from_compiled(compile_bond(bond, settle), clean, tol)


def yield_from_compiled(cb: CompiledBond, clean: float, tol: float = 1e-13) -> float:
    """Safeguarded Newton: bracket + bisection fallback. Deterministic, always converges."""
    target = clean + cb.accrued
    if target <= 0:
        raise ValueError("non-positive price")
    f = cb.freq
    hi, lo = 1.0, -0.25
    while _dirty_or_inf(cb, hi) > target:          # expand upper bracket
        hi *= 2.0
        if hi > 1e6:
            raise ValueError("price unreachable (too low)")
    floor = -0.99 * f
    while _dirty_or_inf(cb, lo) < target:          # expand lower bracket toward -f
        if lo <= floor:
            raise ValueError("price unreachable (too high)")
        lo = max((lo + floor) / 2.0 - 0.25, floor)
    y = min(max(cb.coupon_rate, lo + 1e-9), hi)
    for _ in range(200):
        base = 1.0 + y / f
        p = sum(c * base ** -e for c, e in zip(cb.cfs, cb.exps)) - target
        if p > 0:
            lo = y
        else:
            hi = y
        if abs(p) <= tol * target or hi - lo < 1e-16:
            return y
        dp = -sum(c * e / f * base ** (-e - 1) for c, e in zip(cb.cfs, cb.exps))
        yn = y - p / dp if dp != 0 else (lo + hi) / 2
        y = yn if lo < yn < hi else (lo + hi) / 2
    return y


def price_from_curve(bond: Bond, settle: date, curve: Curve, spread: float = 0.0) -> Analytics:
    """Discount at business-day-adjusted pay dates on a zero curve (+ parallel spread)."""
    cb = compile_bond(bond, settle)
    dirty = sum(c * curve.df(t, spread) for c, t in zip(cb.cfs, cb.pay_times))
    return Analytics(dirty - cb.accrued, dirty, cb.accrued, float("nan"), float("nan"),
                     float("nan"), float("nan"))
