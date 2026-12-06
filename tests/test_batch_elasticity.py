import math
from math import log
import pytest
from datetime import date
from bondengine import estimate_elasticity, price_yield_elasticity, demand, Bond, compile_bond
from bondengine.batch import price_many, price_one, Request
from bondengine.generate import random_requests, tick_stream
from bondengine.pricing import analytics


def test_parallel_equals_serial_bitwise_and_ordered():
    reqs = random_requests(400, 3)
    serial = price_many(reqs, 1)
    par = price_many(reqs, workers=2, chunk=50)        # forces a real process pool
    assert par == serial
    assert [r[0] for r in par] == [r.yld for r in reqs]   # order preserved


def test_tick_stream_cache_does_not_change_results():
    reqs = tick_stream(30, 5)
    compile_bond.cache_clear()
    cold = [price_one(r) for r in reqs]
    warm = [price_one(r) for r in reqs]
    assert cold == warm


def test_request_needs_exactly_one_input():
    b = Bond(date(2024, 1, 15), date(2026, 1, 15), 0.05)
    with pytest.raises(ValueError):
        price_one(Request(b, date(2025, 1, 1)))
    with pytest.raises(ValueError):
        price_one(Request(b, date(2025, 1, 1), yld=0.05, clean=100.0))


def test_demand_elasticity_recovered_exactly():
    ps = [95, 97, 99, 100, 101, 103, 106]
    qs = [demand(p, 100, 1000, -2.5) for p in ps]
    f = estimate_elasticity(ps, qs)
    assert f.elasticity == pytest.approx(-2.5, abs=1e-12) and f.r2 == pytest.approx(1.0)
    assert f.revenue_signal().startswith("elastic")
    g = estimate_elasticity(ps, [demand(p, 100, 1000, -0.4) for p in ps])
    assert g.revenue_signal().startswith("inelastic")


def test_demand_elasticity_noisy_ci_covers_truth():
    import random
    rng = random.Random(1)
    ps = [90 + 0.2 * i for i in range(100)]
    qs = [demand(p, 100, 1000, -1.8) * math.exp(rng.gauss(0, 0.05)) for p in ps]
    f = estimate_elasticity(ps, qs)
    assert abs(f.elasticity + 1.8) < 3 * f.stderr


@pytest.mark.parametrize("p,q", [([1, 2], [1, 2]), ([1, 1, 1], [1, 2, 3]), ([1, 2, -3], [1, 2, 3]), ([1, 2, 3], [0, 1, 2])])
def test_elasticity_input_validation(p, q):
    with pytest.raises(ValueError):
        estimate_elasticity(p, q)


def test_price_yield_elasticity_matches_finite_difference():
    b = Bond(date(2024, 2, 15), date(2034, 2, 15), 0.045)
    cb = compile_bond(b, date(2025, 3, 3))
    y, h = 0.043, 1e-6
    p = lambda yy: analytics(cb, yy).dirty
    fd = (log(p(y + h)) - log(p(y - h))) / (log(y + h) - log(y - h))
    assert price_yield_elasticity(analytics(cb, y).modified, y) == pytest.approx(fd, rel=1e-5)
