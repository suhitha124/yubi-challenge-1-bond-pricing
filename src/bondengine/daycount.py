"""Day-count conventions. All functions are pure and deterministic."""
from __future__ import annotations
from calendar import isleap
from .schedule import days_in_month
from datetime import date
from enum import Enum


class DayCount(str, Enum):
    ACT_360 = "ACT/360"
    ACT_365F = "ACT/365F"
    THIRTY_360_US = "30/360US"      # US bond basis (ISDA 30/360)
    THIRTY_E_360 = "30E/360"        # Eurobond basis
    ACT_ACT_ISDA = "ACT/ACT ISDA"
    ACT_ACT_ICMA = "ACT/ACT ICMA"   # needs reference period + frequency


def _last_day_of_feb(d: date) -> bool:
    return d.month == 2 and d.day == days_in_month(d.year, 2)


def days_30_360_us(a: date, b: date) -> int:
    d1, d2 = a.day, b.day
    if _last_day_of_feb(a) and _last_day_of_feb(b):
        d2 = 30
    if _last_day_of_feb(a):
        d1 = 30
    if d2 == 31 and d1 >= 30:
        d2 = 30
    if d1 == 31:
        d1 = 30
    return 360 * (b.year - a.year) + 30 * (b.month - a.month) + (d2 - d1)


def days_30e_360(a: date, b: date) -> int:
    d1, d2 = min(a.day, 30), min(b.day, 30)
    return 360 * (b.year - a.year) + 30 * (b.month - a.month) + (d2 - d1)


def _ydays(y: int) -> int:
    return 366 if isleap(y) else 365


def year_fraction(dc: DayCount, start: date, end: date,
                  ref_start: date | None = None, ref_end: date | None = None,
                  freq: int | None = None) -> float:
    """Year fraction between start and end (start <= end)."""
    if end < start:
        raise ValueError("end before start")
    if end == start:
        return 0.0
    if dc is DayCount.ACT_360:
        return (end - start).days / 360.0
    if dc is DayCount.ACT_365F:
        return (end - start).days / 365.0
    if dc is DayCount.THIRTY_360_US:
        return days_30_360_us(start, end) / 360.0
    if dc is DayCount.THIRTY_E_360:
        return days_30e_360(start, end) / 360.0
    if dc is DayCount.ACT_ACT_ISDA:
        y1, y2 = start.year, end.year
        if y1 == y2:
            return (end - start).days / _ydays(y1)
        return ((date(y1 + 1, 1, 1) - start).days / _ydays(y1)
                + (y2 - y1 - 1)
                + (end - date(y2, 1, 1)).days / _ydays(y2))
    if dc is DayCount.ACT_ACT_ICMA:
        if ref_start is None or ref_end is None or not freq:
            raise ValueError("ACT/ACT ICMA needs ref_start, ref_end and freq")
        return (end - start).days / ((ref_end - ref_start).days * freq)
    raise ValueError(f"unsupported day count {dc}")
