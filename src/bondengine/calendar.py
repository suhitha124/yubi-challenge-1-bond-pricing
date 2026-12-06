"""Business-day calendars and adjustment conventions."""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import date, timedelta
from enum import Enum


class BusinessDayConvention(str, Enum):
    UNADJUSTED = "UNADJUSTED"
    FOLLOWING = "FOLLOWING"
    MODIFIED_FOLLOWING = "MODIFIED_FOLLOWING"
    PRECEDING = "PRECEDING"


@dataclass(frozen=True)
class Calendar:
    """Weekends (Sat/Sun) plus an explicit holiday set."""
    holidays: frozenset = field(default_factory=frozenset)

    def is_business_day(self, d: date) -> bool:
        return d.weekday() < 5 and d not in self.holidays

    def adjust(self, d: date, bdc: BusinessDayConvention) -> date:
        if bdc is BusinessDayConvention.UNADJUSTED or self.is_business_day(d):
            return d
        if bdc is BusinessDayConvention.FOLLOWING:
            return self._roll(d, 1)
        if bdc is BusinessDayConvention.PRECEDING:
            return self._roll(d, -1)
        if bdc is BusinessDayConvention.MODIFIED_FOLLOWING:
            f = self._roll(d, 1)
            return f if f.month == d.month else self._roll(d, -1)
        raise ValueError(bdc)

    def _roll(self, d: date, step: int) -> date:
        d += timedelta(days=step)
        while not self.is_business_day(d):
            d += timedelta(days=step)
        return d


WEEKENDS_ONLY = Calendar()
