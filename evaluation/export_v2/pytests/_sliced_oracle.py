"""The engine-patch oracle of the bit-sliced adder, extended to every cost path a freed pair reads (rule-freeing, row group D).

`test_sliced_add_overlay.engine_with_sliced_adders` is the REFERENCE implementation of the rule as an engine change, applied at run
time by monkeypatching (nothing on disk changes): `l2q_full` (the full run: census keys and `level_callees`) and `tcost`
(`_level_call_graph`, the board). Two more engine paths price the same adders and that oracle leaves as the engine wrote them:

  * `forshor_qualtran.cost_conventions` + `forshor_qualtran.policy.ToomCookTable.census`: "engine 2" of the single-product boards
    (`policy_view.levels`, `crosscheck.l2q_count`) and the tree overlay's PhaseProduct price (`tree_overlay.price_pp`), which
    takes `sides` (2 for PhaseProduct, 3 for PhaseTripleProduct).

`engine_with_sliced_adders_v2` is the first oracle PLUS that second path, so a price computed under it is the price of one engine in
which every shifted `addScaled` is one adder of width `w2 - sh` on every path. A freed pair's overlay price (on the UNMODIFIED
engine, through `sliced_v2`) must equal the unmodified overlay run under this context, to the last bit.
"""
from __future__ import annotations

import contextlib
import re

SHIFT_KEY = re.compile(r"^addScaled_(neg|pos)_b(\d+)$")


@contextlib.contextmanager
def engine_with_sliced_adders_v2(eng):
    from qualtran import QInt
    from qualtran.bloqs.arithmetic import Add, Subtract
    from qualtran.bloqs.basic_gates import CNOT
    import forshor_qualtran.cost_conventions as fcc
    import forshor_qualtran.policy as fpol
    from test_sliced_add_overlay import _clear_caches, engine_with_sliced_adders

    import tcost.tables as ttab
    orig_census, orig_level = fpol.ToomCookTable.census, fcc.level_callees
    orig_tcensus = ttab.Table.census

    def census(self):
        c = dict(orig_census(self))
        for o in self.ops:
            if o["op"] == "addScaled" and o.get("shift", 0):
                k = f"addScaled_{'neg' if o.get('negSrc') else 'pos'}_b{int(o['shift'])}"
                c[k] = c.get(k, 0) + 1
        return c

    def tcensus(self):
        c = dict(orig_tcensus(self))
        for op in self.ops:
            if op[0] == "addScaled" and op[4] > 0:
                k = f"addScaled_{'neg' if op[3] else 'pos'}_b{int(op[4])}"
                c[k] = c.get(k, 0) + 1
        return c

    def level_callees(cen, w2, spec, sides=2):
        base = dict(cen)
        shifted = [(k, v) for k, v in base.items() if SHIFT_KEY.match(k)]
        if not shifted:
            return orig_level(base, w2, spec, sides)
        for k, v in shifted:
            del base[k]
            base["addScaled"] -= v
            if SHIFT_KEY.match(k).group(1) == "neg":
                base["addScaled_negSrc"] -= v
        assert spec.negsrc == "subtract"
        out = orig_level(base, w2, spec, sides)
        for k, v in shifted:
            neg, b = SHIFT_KEY.match(k).group(1) == "neg", int(SHIFT_KEY.match(k).group(2))
            m = w2 - b
            if m <= 0:
                continue
            blk = CNOT() if m == 1 else (Subtract if neg else Add)(QInt(m))
            out[blk] = out.get(blk, 0) + sides * v
        return out

    def clear():
        _clear_caches()
        from export_v2 import tree_view        # the tree view's own memo of tcost's counts (keyed by tables and widths, not by the patch)
        tree_view._counts.cache_clear()

    with engine_with_sliced_adders(eng):
        clear()
        fpol.ToomCookTable.census, fcc.level_callees, ttab.Table.census = census, level_callees, tcensus
        try:
            yield
        finally:
            fpol.ToomCookTable.census, fcc.level_callees, ttab.Table.census = orig_census, orig_level, orig_tcensus
            clear()
