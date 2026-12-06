import math
import random
from datetime import date
import pytest
from bondengine import (Bond, DayCount, Curve, price_from_yield, yield_from_price, price_from_curve,
                        compile_bond, BusinessDayConvention, Calendar)
from bondengine.pricing import analytics
from bondengine.generate import random_requests
from bondengine.reference import dirty_reference


def test_excel_price_reference():
    # Microsoft documented example for PRICE(): 94.63436162
    b = Bond(date(2007, 11, 15), date(2017, 11, 15), 0.0575, 2, DayCount.THIRTY_360_US)
    assert price_from_yield(b, date(2008, 2, 15), 0.065).clean == pytest.approx(94.63436162, abs=1e-7)


def test_excel_yield_reference():
    # Microsoft documented example for YIELD(): 0.065
    b = Bond(date(2007, 11, 15), date(2016, 11, 15), 0.0575, 2, DayCount.THIRTY_360_US)
    assert yield_from_price(b, date(2008, 2, 15), 95.04287) == pytest.approx(0.065, abs=2e-7)


def test_par_at_coupon_on_coupon_date():
    for dc in (DayCount.THIRTY_360_US, DayCount.THIRTY_E_360, DayCount.ACT_ACT_ICMA):
        for f in (1, 2, 4, 12):
            b = Bond(date(2024, 3, 15), date(2034, 3, 15), 0.0625, f, dc)
            a = price_from_yield(b, date(2027, 3, 15), 0.0625)
            assert a.clean == pytest.approx(100.0, abs=1e-9) and a.accrued == 0.0


def test_zero_coupon_closed_form():
    b = Bond(date(2024, 1, 15), date(2029, 1, 15), 0.0, 2, DayCount.THIRTY_360_US)
    a = price_from_yield(b, date(2024, 1, 15), 0.07)
    assert a.clean == pytest.approx(100 / 1.035 ** 10, rel=1e-13)
    assert a.macaulay == pytest.approx(5.0, rel=1e-12)       # zero: Macaulay == maturity


def test_dirty_equals_clean_plus_accrued_and_bounds():
    for r in random_requests(400, 5):
        cb = compile_bond(r.bond, r.settle)
        a = analytics(cb, r.yld)
        assert a.dirty == pytest.approx(a.clean + a.accrued, rel=1e-14)
        assert 0.0 <= a.accrued <= max(cb.cfs) + 1e-9
        assert a.dirty > 0 and math.isfinite(a.clean) and a.modified > 0 and a.convexity > 0


def test_price_strictly_decreasing_in_yield():
    for r in random_requests(150, 6):
        cb = compile_bond(r.bond, r.settle)
        ys = [i * 0.01 for i in range(-3, 25)]
        ps = [analytics(cb, y).dirty for y in ys]
        assert all(a > b for a, b in zip(ps, ps[1:]))


def test_yield_roundtrip_random():
    for r in random_requests(600, 7):
        cb = compile_bond(r.bond, r.settle)
        clean = analytics(cb, r.yld).clean
        y2 = yield_from_price(r.bond, r.settle, clean)
        assert analytics(cb, y2).clean == pytest.approx(clean, rel=1e-11, abs=1e-9)


def test_dv01_and_convexity_match_finite_difference():
    b = Bond(date(2024, 2, 15), date(2034, 2, 15), 0.045)
    s, y, h = date(2025, 3, 3), 0.043, 1e-5
    cb = compile_bond(b, s)
    up, mid, dn = (analytics(cb, y + k * h).dirty for k in (1, 0, -1))
    a = analytics(cb, y)
    assert a.modified == pytest.approx(-(up - dn) / (2 * h) / mid, rel=1e-7)
    assert a.convexity == pytest.approx((up - 2 * mid + dn) / h ** 2 / mid, rel=1e-5)
    assert a.dv01 == pytest.approx(-(up - dn) / (2 * h) * 1e-4, rel=1e-7)


def test_decimal_reference_parity():
    worst = 0.0
    for r in random_requests(300, 8):
        got = analytics(compile_bond(r.bond, r.settle), r.yld).dirty
        ref = dirty_reference(r.bond, r.settle, r.yld)
        worst = max(worst, abs((ref - __import__("decimal").Decimal(got)) / ref))
    assert worst < 1e-12


def test_deterministic_bitwise():
    rs = random_requests(200, 9)
    run = lambda: [analytics(compile_bond(r.bond, r.settle), r.yld) for r in rs]
    compile_bond.cache_clear()
    a = run()
    compile_bond.cache_clear()
    assert a == run()


def test_extreme_yields_and_long_monthly_bond():
    b = Bond(date(2024, 1, 31), date(2054, 1, 31), 0.12, 12, DayCount.ACT_360)
    for y in (-0.5, -0.05, 0.0, 0.5, 5.0):
        cb = compile_bond(b, date(2024, 6, 3))
        assert math.isfinite(analytics(cb, y).clean)
    for y in (-0.5, 5.0):                         # solver survives huge/negative-yield prices
        clean = analytics(compile_bond(b, date(2024, 6, 3)), y).clean
        assert yield_from_price(b, date(2024, 6, 3), clean) == pytest.approx(y, abs=1e-8)


def test_settlement_edges():
    b = Bond(date(2024, 1, 15), date(2026, 1, 15), 0.05)
    with pytest.raises(ValueError):
        compile_bond(b, date(2026, 1, 15))        # at maturity
    with pytest.raises(ValueError):
        compile_bond(b, date(2023, 12, 31))       # before issue
    a = price_from_yield(b, date(2026, 1, 14), 0.05)   # one day before maturity
    assert a.dirty == pytest.approx(102.5 * 1.025 ** (-1 / 180), rel=1e-12)
    assert price_from_yield(b, b.issue, 0.05).accrued == 0.0


def test_unreachable_and_invalid_prices_raise():
    b = Bond(date(2024, 1, 15), date(2026, 1, 15), 0.05)
    with pytest.raises(ValueError):
        yield_from_price(b, date(2025, 12, 1), 1e9)
    with pytest.raises(ValueError):
        yield_from_price(b, date(2025, 12, 1), -5.0)
    with pytest.raises(ValueError):
        Bond(date(2024, 1, 1), date(2025, 1, 1), -0.01)


def test_stub_coupon_is_prorated():
    b = Bond(date(2024, 3, 20), date(2027, 1, 15), 0.06, 2, DayCount.ACT_ACT_ICMA)
    cb = compile_bond(b, b.issue)
    assert cb.cfs[0] == pytest.approx(100 * 0.06 / 2 * (117 / 182), rel=1e-12)   # Mar20->Jul15 of Jan15->Jul15 period


def test_holiday_shifts_pay_dates_not_accrual_math():
    cal = Calendar(frozenset())
    sat = Bond(date(2024, 2, 29), date(2026, 8, 29), 0.05, 2, bdc=BusinessDayConvention.FOLLOWING, calendar=cal)
    plain = Bond(date(2024, 2, 29), date(2026, 8, 29), 0.05, 2)
    s = date(2025, 1, 2)
    assert price_from_yield(sat, s, 0.05).clean == price_from_yield(plain, s, 0.05).clean   # street yield maths unadjusted
    assert compile_bond(sat, s).pay_times != compile_bond(plain, s).pay_times               # curve timing adjusted


def test_curve_pricing():
    b = Bond(date(2024, 1, 15), date(2029, 1, 15), 0.05)
    s = date(2024, 1, 15)
    flat = Curve((1.0, 10.0), (0.04, 0.04))
    cb = compile_bond(b, s)
    expect = sum(c * math.exp(-0.04 * t) for c, t in zip(cb.cfs, cb.pay_times))
    assert price_from_curve(b, s, flat).dirty == pytest.approx(expect, rel=1e-14)
    assert price_from_curve(b, s, flat, 0.01).dirty < price_from_curve(b, s, flat).dirty
    assert flat.zero(0.1) == 0.04 and flat.zero(99) == 0.04            # flat extrapolation
    with pytest.raises(ValueError):
        Curve((2.0, 1.0), (0.01, 0.02))
