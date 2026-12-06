"""`python -m bondengine` : end-to-end demo + benchmark on seeded data (< 3 min)."""
from __future__ import annotations
import json, os, platform, statistics, sys, time
from datetime import date

from .batch import Request, price_many, price_one
from .bond import Bond
from .curve import Curve
from .daycount import DayCount
from .elasticity import estimate_elasticity, price_yield_elasticity
from .generate import random_requests, tick_stream
from .bond import _cached_schedule
from .pricing import compile_bond, price_from_curve, price_from_yield, yield_from_price


def sample_table() -> None:
    print("== Sample term sheets ==")
    samples = [
        ("UST-style 4.5% 10Y 30/360", Bond(date(2024, 2, 15), date(2034, 2, 15), 0.045), date(2025, 3, 3), 0.043),
        ("Corp 9.25% 3Y ACT/365F qtr", Bond(date(2024, 6, 30), date(2027, 6, 30), 0.0925, 4, DayCount.ACT_365F), date(2025, 1, 10), 0.101),
        ("Gilt-style 4% ACT/ACT ICMA", Bond(date(2023, 1, 22), date(2033, 1, 22), 0.04, 2, DayCount.ACT_ACT_ICMA), date(2025, 5, 1), 0.039),
        ("Zero 5Y 30E/360", Bond(date(2024, 1, 31), date(2029, 1, 31), 0.0, 1, DayCount.THIRTY_E_360), date(2025, 1, 31), 0.07),
    ]
    print(f"{'bond':32s}{'yield':>8s}{'clean':>10s}{'accrued':>9s}{'modDur':>8s}{'convex':>9s}{'DV01':>8s}{'P-y elast':>10s}")
    for name, b, s, y in samples:
        a = price_from_yield(b, s, y)
        assert abs(yield_from_price(b, s, a.clean) - y) < 1e-10
        print(f"{name:32s}{y:8.4%}{a.clean:10.4f}{a.accrued:9.4f}{a.modified:8.3f}{a.convexity:9.2f}{a.dv01:8.4f}"
              f"{price_yield_elasticity(a.modified, y):10.3f}")
    b, s = samples[0][1], samples[0][2]
    curve = Curve((0.5, 1, 2, 5, 10), (0.042, 0.041, 0.040, 0.041, 0.043))
    print(f"\nCurve price of {samples[0][0]}: clean={price_from_curve(b, s, curve).clean:.4f}")
    # demand elasticity demo (synthetic observed order sizes at quoted prices)
    prices = [98.0, 99.0, 100.0, 101.0, 102.0]
    qty = [1300.0, 1150.0, 1000.0, 870.0, 770.0]
    fit = estimate_elasticity(prices, qty)
    print(f"Demand elasticity: e={fit.elasticity:.3f} (se {fit.stderr:.3f}, R2 {fit.r2:.4f}) -> {fit.revenue_signal()}")


def latency_us(reqs, k=20000) -> list:
    out = []
    for r in reqs[:k]:
        t = time.perf_counter_ns()
        price_one(r)
        out.append((time.perf_counter_ns() - t) / 1e3)
    return out


def main() -> int:
    n = int(os.environ.get("BOND_N", "20000"))
    workers = int(os.environ.get("BOND_WORKERS", str(min(4, os.cpu_count() or 1))))
    sample_table()
    print(f"\n== Benchmark: {n:,} random bonds (seed=42), workers={workers} ==")
    fwd = random_requests(n, 42)
    inv = random_requests(n, 7, price_mode=True)
    ticks = tick_stream(2000, max(1, n // 2000))       # n requests over 2,000 static bonds
    # warm schedule cache is NOT assumed: each bond is unique, so schedule build is included.
    res = {}
    for label, reqs, w in (("cold yield->price serial", fwd, 1), ("cold price->yield serial", inv, 1),
                           ("cold yield->price parallel", fwd, workers),
                           ("tick stream serial (2k bonds)", ticks, 1)):
        compile_bond.cache_clear(); _cached_schedule.cache_clear()   # every run starts cold
        t = time.perf_counter(); out = price_many(reqs, w); dt = time.perf_counter() - t
        res[label] = {"seconds": round(dt, 3), "bonds_per_sec": round(n / dt)}
        print(f"{label:32s}{dt:8.2f}s  {n/dt:12,.0f} bonds/s")
        if label.endswith("parallel"):   # correctness check; speedup needs >1 core (see SUBMISSION.md)
            assert out == price_many(reqs, 1), "parallel != serial"
    rt = max(abs(price_one(Request(r.bond, r.settle, yld=o[0]))[1] - r.clean) for r, o in zip(inv[:5000], price_many(inv[:5000])))
    lat = sorted(latency_us(random_requests(20000, 99)))
    q = lambda p: lat[int(p * (len(lat) - 1))]
    res["latency_us"] = {"p50": round(q(.5), 1), "p95": round(q(.95), 1), "p99": round(q(.99), 1)}
    res["max_price_roundtrip_error"] = rt
    res["env"] = {"python": platform.python_version(), "cpu": os.cpu_count(), "platform": platform.platform()}
    print(f"latency per bond (incl. schedule build, us): p50={q(.5):.1f} p95={q(.95):.1f} p99={q(.99):.1f}")
    print(f"max |price->yield->price| error over 5,000 bonds: {rt:.2e}")
    os.makedirs("out", exist_ok=True)
    json.dump(res, open("out/benchmark.json", "w"), indent=2)
    print("wrote out/benchmark.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
