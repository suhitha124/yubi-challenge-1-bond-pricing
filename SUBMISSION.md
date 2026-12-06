# Problem 1 – High-Precision Bond Pricing Engine
**Candidate Name:** Papasani Suhitha
**Institution & Roll Identifier:** VIT-AP University | 23BCE7826
**GitHub Repository Link:** https://github.com/suhitha124/yubi-challenge-1-bond-pricing
**Target Commit Hash:**860343591c2660f9901e06f5901f4180562c9ba4

## 1. Problem Definition
Price fixed-income instruments deterministically at high throughput from term sheets (coupon, frequency, day-count, business-day rules, stubs, EOM) and market data (yield, price, zero curve), and quantify price sensitivity: duration, convexity, DV01 and price elasticity (demand and price-yield).

## 2. Solution Approach with Use Case
1. Trader/system supplies a `Bond` term sheet and settlement date.
2. Engine builds the schedule (once, cached) and compiles settlement-specific cash flows.
3. Given a yield it returns clean/dirty/accrued and risk; given a clean price it solves the yield; given a zero curve (+spread) it discounts on adjusted pay dates.
4. `price_many` reprices thousands of bonds per market-data tick.
5. Elasticity: fit ln Q = a + e·ln P from observed order sizes; |e|>1 ⇒ cutting price raises revenue.

Trade-offs: float64 hot path with a 60-digit Decimal reference for parity (speed vs. exactness); yield maths uses unadjusted accrual dates (market convention) while curve discounting uses adjusted pay dates; stdlib-only for reproducibility over NumPy speed.

## 3. User Interface
CLI (`python -m bondengine`) printing a term-sheet table, benchmark and `out/benchmark.json`; Python API in README.

## 4. System Architecture & Technical Approach
Street convention: Dirty = Σ CFₖ/(1+y/f)^(w+k), w = fraction of current period remaining, Accrued = coupon·(1−w). Coupons are prorated by the day-count (stub-aware; ACT/ACT ICMA uses notional reference periods). Day-counts: ACT/360, ACT/365F, 30/360 US, 30E/360, ACT/ACT ISDA & ICMA. Schedules are generated backward from maturity, each date derived from the anchor (no month-end drift).
Yield solver: bracket + Newton with bisection fallback (monotone price ⇒ guaranteed convergence; handles overflow at deeply negative yields). Analytics are closed-form (no bumping). Immutable dataclasses/NamedTuples + `lru_cache` on pure functions give safe memoisation; `multiprocessing.Pool.map` preserves order.

## 5. Invariants, Concurrency & Edge Conditions
Invariants (tested): par price when yield = coupon on a coupon date; price strictly decreasing in yield; dirty = clean + accrued, 0 ≤ accrued ≤ coupon; yield→price round-trip ≤1.5e-11; analytics match finite differences; float vs 60-digit Decimal relative error <1e-12; bit-identical results cold/warm cache and serial/parallel, order preserved; matches Microsoft-documented Excel PRICE/YIELD examples.
Edge cases: Feb-29/EOM, day-30 clipping, short first stubs, issue on coupon date, settlement at issue/maturity/day before maturity, holidays and all four BDCs, zero coupon, 30-year monthly bonds, yields from −50% to 500%, unreachable or non-positive prices, invalid curves/inputs.

## 6. Empirical Benchmarks
Env: 1 vCPU, Python 3.12.3, Linux; 20,000 seeded random bonds (mixed freq/day-count/BDC, 0–30y), schedule build included (cold caches).
| Workload | Throughput |
|---|---|
| Yield→price, unique bonds | ~4,600 /s |
| Price→yield (solver), unique bonds | ~3,600 /s |
| Tick stream: 2,000 static bonds, 20k ticks | ~31,000 /s |
Per-bond latency (cold, yield→price): p50 91 µs, p95 563 µs, p99 925 µs. Parallel speed-up not measured (1 vCPU); only correctness (bit-equality) verified.

## 7. Trade-Off Analysis & Scalability Limits
Space vs. speed: caches (16k compiled, 8k schedules) trade memory for ~7× tick throughput. At 10× volume the bottleneck is cold schedule construction (Python date arithmetic, ~75% of cold time) and per-process caches. Remediation: precompute schedules at bond onboarding into a shared store, vectorise cash-flow pricing with NumPy/Rust over yield grids, shard by ISIN across workers, and keep bit-level determinism via fixed summation order.

## 8. AI Assistance Audit Log
Tool: Claude (Anthropic) used to draft code and tests; all outputs run and reviewed.
Flaws found:
- Solver lower bracket was fixed at y = −0.99·f; on 30-year monthly bonds `(0.01)^-360` raised `OverflowError` (found when the benchmark crashed). Fix: start at −0.25, widen toward −f, treat overflow as +∞.
- A generated test assumed simple interest in the final fractional period; the street convention compounds (1.025^(−1/180)). Diagnosis: re-derived the formula; the engine was right, the test was wrong.
- Benchmark generator produced unreachable random prices (e.g. 130 one week before a zero matures); fix: derive quotes from hidden yields.
