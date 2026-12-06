"""Independent 60-digit Decimal reference pricer (slow). Used to prove numerical parity."""
from __future__ import annotations
from datetime import date
from decimal import Decimal, localcontext

from .bond import Bond
from .pricing import compile_bond


def dirty_reference(bond: Bond, settle: date, y: float) -> Decimal:
    cb = compile_bond(bond, settle)
    with localcontext() as ctx:
        ctx.prec = 60
        base = Decimal(1) + Decimal(y) / Decimal(cb.freq)
        total = Decimal(0)
        for c, e in zip(cb.cfs, cb.exps):
            total += Decimal(c) / (base ** Decimal(e))   # Decimal power: exact-ish at prec 60
        return total
