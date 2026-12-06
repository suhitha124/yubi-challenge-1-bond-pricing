# Yubi Challenge – Problem 1: High-Precision Bond Pricing Engine

Deterministic, dependency-free (stdlib only) bond pricer: day-counts, calendars/business-day
rules, stub-aware schedules, street-convention price/yield, clean/dirty/accrued, duration,
convexity, DV01, zero-curve pricing, and price-elasticity estimation.

## Run (one command, ~40 s)
```bash
make run            # or:  docker build -t yubi-bond . && docker run --rm yubi-bond
make test           # 40 tests (unit, edge-case, invariant)
```
`make run` prints sample term-sheet pricing, then benchmarks on seeded synthetic data and writes `out/benchmark.json`.
Python 3.12; the only dependency (pytest + 3 transitive) is pinned in `requirements.lock`; Docker base image is pinned.

## Execution flow
```
Bond (term sheet) --> schedule.build_schedule  (backward from maturity, EOM rule, stub, BDC pay dates; lru_cached)
                  --> pricing.compile_bond(bond, settle)  (cash flows, fractional exponents, accrued; lru_cached)
                  --> price_from_yield / yield_from_price (bracketed Newton) / price_from_curve
                  --> analytics: clean, dirty, accrued, Macaulay, modified, convexity, DV01
batch.price_many  --> serial or multiprocessing Pool (order-preserving, bit-identical results)
elasticity        --> log-log OLS demand elasticity (+SE, R²) and price-yield elasticity (-ModDur*y)
```
## Layout
`src/bondengine/` core (daycount, calendar, schedule, bond, pricing, curve, elasticity, batch, reference, generate) ·
`tests/` · `SUBMISSION.md` · `Dockerfile` · `Makefile`

## Library use
```python
from datetime import date
from bondengine import Bond, DayCount, price_from_yield, yield_from_price
b = Bond(date(2024,2,15), date(2034,2,15), 0.045, freq=2, day_count=DayCount.THIRTY_360_US)
a = price_from_yield(b, date(2025,3,3), 0.043)   # a.clean, a.accrued, a.modified, a.dv01 ...
y = yield_from_price(b, date(2025,3,3), a.clean)
```
