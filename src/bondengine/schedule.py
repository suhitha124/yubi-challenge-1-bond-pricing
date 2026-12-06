"""Cash-flow schedule generation (backward from maturity, with stubs and EOM rule)."""
from __future__ import annotations
from typing import NamedTuple
from datetime import date
from functools import lru_cache

from .calendar import BusinessDayConvention, Calendar


class Period(NamedTuple):
    start: date        # accrual start (issue date for the first period)
    end: date          # unadjusted accrual end / coupon date
    ref_start: date    # regular (notional) period start, used by ACT/ACT ICMA
    ref_end: date
    pay_date: date     # end adjusted by business-day convention


_DIM = (31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def days_in_month(y: int, m: int) -> int:
    if m == 2 and (y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)):
        return 29
    return _DIM[m - 1]


def add_months(anchor: date, months: int, eom: bool) -> date:
    y, m0 = divmod(anchor.year * 12 + anchor.month - 1 + months, 12)
    m = m0 + 1
    last = days_in_month(y, m)
    return date(y, m, last if eom else min(anchor.day, last))


def is_eom(d: date) -> bool:
    return d.day == days_in_month(d.year, d.month)


def build_schedule(issue: date, maturity: date, freq: int,
                   bdc: BusinessDayConvention = BusinessDayConvention.UNADJUSTED,
                   calendar: Calendar = Calendar(), eom: bool = True) -> tuple[Period, ...]:
    if freq not in (1, 2, 4, 12):
        raise ValueError("freq must be 1, 2, 4 or 12")
    if maturity <= issue:
        raise ValueError("maturity must be after issue")
    step = 12 // freq
    use_eom = eom and is_eom(maturity)
    # Each date is derived from the maturity anchor (no iterative drift).
    dates = [maturity]
    k = 1
    while True:
        d = add_months(maturity, -k * step, use_eom)
        dates.append(d)
        if d <= issue:
            break
        k += 1
    dates.reverse()                       # dates[0] <= issue < dates[1]
    periods = []
    for i in range(1, len(dates)):
        ref_s, ref_e = dates[i - 1], dates[i]
        start = issue if i == 1 else ref_s
        periods.append(Period(start, ref_e, ref_s, ref_e, calendar.adjust(ref_e, bdc)))
    return tuple(periods)
