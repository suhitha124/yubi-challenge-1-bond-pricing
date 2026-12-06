"""Term-sheet model."""
from __future__ import annotations
from dataclasses import dataclass
from datetime import date

from .calendar import BusinessDayConvention, Calendar
from .daycount import DayCount
from .schedule import Period, build_schedule


@dataclass(frozen=True)
class Bond:
    issue: date
    maturity: date
    coupon: float                      # annual rate, e.g. 0.0725
    freq: int = 2                      # coupons per year
    day_count: DayCount = DayCount.THIRTY_360_US
    face: float = 100.0
    redemption: float = 100.0          # % of face repaid at maturity
    bdc: BusinessDayConvention = BusinessDayConvention.UNADJUSTED
    calendar: Calendar = Calendar()
    eom: bool = True

    def __post_init__(self):
        if self.coupon < 0 or self.face <= 0 or self.redemption < 0:
            raise ValueError("invalid coupon/face/redemption")

    def schedule(self) -> tuple[Period, ...]:
        return _cached_schedule(self)

    def coupon_amount(self, p: Period) -> float:
        from .daycount import year_fraction
        return self.face * self.coupon * year_fraction(
            self.day_count, p.start, p.end, p.ref_start, p.ref_end, self.freq)


from functools import lru_cache


@lru_cache(maxsize=8192)
def _cached_schedule(b: Bond) -> tuple[Period, ...]:
    return build_schedule(b.issue, b.maturity, b.freq, b.bdc, b.calendar, b.eom)
