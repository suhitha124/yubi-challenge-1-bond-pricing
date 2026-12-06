from datetime import date
import pytest
from bondengine import DayCount, year_fraction, BusinessDayConvention as B, Calendar, build_schedule


def yf(dc, a, b, **kw):
    return year_fraction(dc, a, b, **kw)


def test_isda_actact_known_value():
    # ISDA definitions example: 61/365 + 121/366
    assert yf(DayCount.ACT_ACT_ISDA, date(2003, 11, 1), date(2004, 5, 1)) == pytest.approx(61 / 365 + 121 / 366, abs=1e-15)


def test_30_360_us_vs_eurobond_differ_on_feb_eom():
    a, b = date(2023, 2, 28), date(2023, 3, 31)
    assert yf(DayCount.THIRTY_360_US, a, b) == pytest.approx(30 / 360)
    assert yf(DayCount.THIRTY_E_360, a, b) == pytest.approx(32 / 360)


def test_30_360_month_end_rules():
    assert yf(DayCount.THIRTY_360_US, date(2024, 1, 31), date(2024, 3, 31)) == pytest.approx(60 / 360)
    # one full year is exactly 1.0 under every 30/360 variant
    for dc in (DayCount.THIRTY_360_US, DayCount.THIRTY_E_360):
        assert yf(dc, date(2023, 5, 17), date(2024, 5, 17)) == 1.0


def test_act_conventions_and_leap_day():
    a, b = date(2024, 2, 28), date(2024, 3, 1)       # spans leap day: 2 days
    assert yf(DayCount.ACT_360, a, b) == 2 / 360
    assert yf(DayCount.ACT_365F, a, b) == 2 / 365
    assert yf(DayCount.ACT_ACT_ISDA, a, b) == 2 / 366


def test_icma_regular_period_is_one_over_freq():
    rs, re = date(2024, 1, 15), date(2024, 7, 15)
    assert yf(DayCount.ACT_ACT_ICMA, rs, re, ref_start=rs, ref_end=re, freq=2) == pytest.approx(0.5)
    with pytest.raises(ValueError):
        yf(DayCount.ACT_ACT_ICMA, rs, re)


def test_zero_length_and_reversed():
    d = date(2024, 1, 1)
    assert all(yf(dc, d, d, ref_start=d, ref_end=date(2024, 7, 1), freq=2) == 0 for dc in DayCount)
    with pytest.raises(ValueError):
        yf(DayCount.ACT_360, date(2024, 1, 2), d)


def test_bdc():
    cal = Calendar(frozenset({date(2024, 12, 25)}))
    sat = date(2024, 8, 31)                                  # Saturday, month end
    assert cal.adjust(sat, B.FOLLOWING) == date(2024, 9, 2)
    assert cal.adjust(sat, B.MODIFIED_FOLLOWING) == date(2024, 8, 30)   # would cross month
    assert cal.adjust(sat, B.PRECEDING) == date(2024, 8, 30)
    assert cal.adjust(sat, B.UNADJUSTED) == sat
    assert cal.adjust(date(2024, 12, 25), B.FOLLOWING) == date(2024, 12, 26)   # holiday


def test_eom_schedule():
    s = build_schedule(date(2023, 1, 1), date(2025, 2, 28), 2)
    ends = [p.end for p in s]
    assert date(2024, 8, 31) in ends and date(2024, 2, 29) in ends and date(2023, 8, 31) in ends
    s2 = build_schedule(date(2023, 1, 1), date(2025, 2, 28), 2, eom=False)
    assert date(2024, 8, 28) in [p.end for p in s2]


def test_non_eom_day_30_never_drifts():
    s = build_schedule(date(2020, 1, 1), date(2030, 3, 30), 12)
    ends = [p.end for p in s]
    assert ends[-1] == date(2030, 3, 30)
    assert date(2025, 2, 28) in ends and date(2024, 2, 29) in ends     # clipped, not drifted
    assert date(2025, 3, 30) in ends                                     # day restored


def test_short_first_stub_and_contiguity():
    s = build_schedule(date(2024, 3, 20), date(2027, 1, 15), 2)
    assert s[0].start == date(2024, 3, 20) and s[0].ref_start == date(2024, 1, 15)
    assert s[0].end == date(2024, 7, 15)
    for p, q in zip(s, s[1:]):
        assert p.end == q.start                          # no gaps / overlaps
    assert s[-1].end == date(2027, 1, 15)


def test_issue_on_coupon_date_has_no_stub():
    s = build_schedule(date(2024, 1, 15), date(2026, 1, 15), 2)
    assert len(s) == 4 and s[0].start == s[0].ref_start == date(2024, 1, 15)


@pytest.mark.parametrize("args", [(date(2024, 1, 1), date(2024, 1, 1), 2), (date(2025, 1, 1), date(2024, 1, 1), 2),
                                  (date(2024, 1, 1), date(2025, 1, 1), 3)])
def test_invalid_schedule_inputs(args):
    with pytest.raises(ValueError):
        build_schedule(*args)
