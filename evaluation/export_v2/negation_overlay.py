"""The scratch negation option: a policy may declare `negation := .scratch` (ForShor `Shor.NegationMethod.scratch`).

ForShor builds a `LowGate.Negate r` (`r <- -r mod 2^w`) one of two ways, and the policy chooses. `oneQubit` (the default, the
price of every board row so far) complements the register and increments it with Gidney's single-ancilla increment gate: ONE clean
qubit and, for `w` even, `12 w - 28` Toffoli (`10 w - 18` for `w` odd). `scratch` is the construction the framework had before
modular swap 001, kept verbatim as `negateResourcesPreSwap` (`Framework/Gatecount/ResourceModel.lean`): the complement, then a
Cuccaro modulo adder against a clean `w`-bit constant-one register. With `a = cuccaroModAddResources w` (Lean's truncating
subtraction):

    Toffoli  a.toffoli = 2 w - 3         CNOT  a.cnot = 5 w - 7         X  w + (2 w - 6) + 2         clean qubits  w + 1

(`negateResourcesFor_cleanAnc_scratch`: `cleanAnc = w + 1`; the Lean's qubit statements read the same number, `negationScratch`). The
tables, C1-C4, `sorted` and the correctness certificate do not depend on the method; only the charge does. A policy that picks it
trades qubits for T: a negation holds `w + 1` clean qubits (the peak is computed with them) and costs about a sixth of the
Toffolis.

WHAT THIS MODULE PRICES. The single-product boards only: the PhaseProduct board, the PhaseTripleProduct board, and the tree route's
PhaseProduct board. It prices the DIFFERENCE between the two methods and applies it on top of the engine's UNMODIFIED oneQubit view,
exactly as `sliced_add_overlay` does for the shifted adder. Nothing under `evaluation/engine/` changes (any edit there starts a new
epoch): `tcost.negation` and `tcost.bloqs.NegateW` keep their oneQubit counts, and the engine's own bloq pricing (`QECGatesCost`,
`CNOTCount`) prices both sides of the difference. No closed form of T is written here; the scratch counts are written once, in
`scratch_counts`, from the Lean, and checked against the engine's own copy of them (`l2q_full.cost_conventions.negate_resources`
with `impl="legacy"`) and against the engine run with the method patched in (tests).

WHAT CHANGES. Per negate op of a table, at the level's child width `W` and on every side: T, Toffoli, CNOT and Clifford counts
(gate counts, the level rows, the scanned-width cross-check, the PhaseTripleProduct grid-leaf cross-check, the engine-2 price), and the
board's Q: the live-qubit peak with a negating table holding `W + 1` clean qubits (`policy_peak.chain_peak_extra(impl="legacy")`, which
is Lean's `TableData.scratch` / `ptpCleanAncD`). WHAT DOES NOT: rotations, the rotation precision, every table, the static layout
(`qubits_static`, which never contained a negation's scratch) and Lean's own static count. Qualtran's own `QubitCount` cross-check
(`qubits_qualtran_peak`) is NOT priced under this method and is carried as null.

REFUSED BY NAME (`R:negation-...`, `REFUSALS`): the full order-finding board (its overlays carry the one-qubit negation in their
frozen bytes: `readout_overlay`, `primitive_overlay`, `TreeProvider._impl`), and every option beside it (readout, hybrid, approximate-QFT
driver, standalone or full-board primitive, synthesis method, QFT design, PhaseProduct leaf, sliced adder): none of them is priced with
this method, so a combined request is not offered. An omitted option is the default call, byte for byte.
"""
from __future__ import annotations

from functools import lru_cache
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from . import engine, epoch
from .canon import epoch_of

EPOCH = "ab1f8887b1b50e56"
RULE = "scratch-negation-v1"
#: The method this module prices, and the default it replaces. A printed document carries one of the two (`document["negation"]`).
SCRATCH = "scratch"
DEFAULT = "oneQubit"
NEGATIONS = (DEFAULT, SCRATCH)
#: The engine's name for the method (`l2q_full.cost_conventions.NEGATION_IMPL`): the `impl` of `policy_peak`.
IMPL = "legacy"

#: The gate channels of the engine's `gate_counts` (`fullalg._gate_counts`), plus `T`.
CHANNELS = ("and", "toffoli", "cswap", "t", "rotation", "clifford", "measurement", "cnot")

#: Every combination this rule refuses, by stable name. The message always starts with the name.
REFUSALS = {
    "R:negation-full": "the scratch negation is not priced on the full order-finding board: the full board's overlays (readout, "
                       "primitive, tree provider) carry the one-qubit negation, and the full board is not priced under this method",
    "R:negation-readout": "the scratch negation is not priced beside the semiclassical readout: the readout route prices the "
                          "full order-finding run, which carries the one-qubit negation",
    "R:negation-hybrid": "the scratch negation is not priced beside the HRS-PP-hybrid comparator: the comparator prices its "
                         "arithmetic on the full board",
    "R:negation-aqft": "the scratch negation is not priced beside the approximate-QFT driver: the driver prices its multiplication "
                       "on the full board",
    "R:negation-primitive": "the scratch negation is not priced beside a standalone primitive: the primitive's schedule carries the "
                            "one-qubit negation",
    "R:negation-full-primitive": "the scratch negation is not priced beside the full-board primitive (catalyticB2): it prices the "
                                 "full board",
    "R:negation-synthesis": "the scratch negation is not priced beside a synthesis method (fallback, mixed fallback, direct): the "
                            "expected-T terms are priced on the full board",
    "R:negation-design": "the scratch negation is not priced beside a QFT design: a design prices the full order-finding run",
    "R:negation-leaf": "the scratch negation is not priced beside a PhaseProduct leaf: the leaf prices its sites from the one-qubit "
                       "negation's census",
    "R:negation-sliced": "the scratch negation is not priced beside the bit-sliced adder: the two overlays are never stacked",
    "R:negation-lean-peak": "a Q is labelled as Lean-evaluated only for the circuit Lean's proof states, and a scratch-negation circuit "
                            "is a different one",
    "R:negation-form": "the scratch negation is declared as {'method': 'scratch', 'sourceSha256': <64 hex>}",
    "R:negation-epoch": "the scratch negation is qualified against one engine model only",
    "R:negation-panels": "the scratch negation is priced on every panel of the request or on none",
    "R:negation-source": "the panels' scratch-negation annotations name different sources",
    "R:negation-unpriced": "the scratch negation was not priced on every panel of the request",
}


def _refuse(name: str, detail: str = "") -> None:
    raise ValueError(f"{name}: {REFUSALS[name]}" + (f" ({detail})" if detail else ""))


def rule_fingerprint() -> str:
    return sha256(Path(__file__).read_bytes()).hexdigest()


# ------------------------------------------------------------------------------------------------------- the declaration
_HEX = frozenset("0123456789abcdef")


def declared(negation: Any) -> str:
    """`sourceSha256` of the declaration `{"method": "scratch", "sourceSha256": <64 hex>}`: the method is read from the compiled
    document, the sha binds it to the verified source (as the sliced adder's does)."""
    if not (isinstance(negation, dict) and set(negation) == {"method", "sourceSha256"} and negation["method"] == SCRATCH
            and isinstance(negation["sourceSha256"], str) and len(negation["sourceSha256"]) == 64
            and set(negation["sourceSha256"]) <= _HEX):
        _refuse("R:negation-form", f"got {negation!r}")
    return negation["sourceSha256"]


def method_of(document: Any) -> Optional[str]:
    """The method a printed document names: None for `oneQubit` or no `negation` key (the default price), `"scratch"` for the
    scratch negation. Anything else is not a method."""
    if not isinstance(document, dict):
        return None
    value = document.get("negation", DEFAULT)
    if value not in NEGATIONS:
        raise ValueError(f"unknown negation method {value!r}: the boards price {NEGATIONS}")
    return None if value == DEFAULT else value


def binding(document: Any, source: Optional[str]) -> Optional[Dict[str, str]]:
    """`{"method": "scratch", "sourceSha256": <sha256 of the verified source>}` when the printed `document` names the scratch method,
    else None. This dict is the `negation=` argument of `pricing.price_views` and `request.build_request`."""
    if method_of(document) is None:
        return None
    if not isinstance(source, str):
        _refuse("R:negation-form", "the verified source is required to bind the declaration")
    return {"method": SCRATCH, "sourceSha256": sha256(source.encode("utf-8")).hexdigest()}


def check_request(negation: Any, *, boards=(), readout: bool = False, hybrid: Any = None, aqft: Any = None,
                  primitive: Any = None, full_primitive: Any = None, fallback: Any = None, design: Any = None, leaf: Any = None,
                  sliced: Any = None) -> None:
    """Refuse, by name, every combination the option does not compose with. Nothing is priced when this raises."""
    declared(negation)
    if "full" in list(boards):
        _refuse("R:negation-full")
    if readout:
        _refuse("R:negation-readout")
    if hybrid is not None:
        _refuse("R:negation-hybrid")
    if aqft is not None:
        _refuse("R:negation-aqft")
    if primitive:
        _refuse("R:negation-primitive")
    if full_primitive is not None:
        _refuse("R:negation-full-primitive")
    if fallback:
        _refuse("R:negation-synthesis")
    if design is not None:
        _refuse("R:negation-design")
    if leaf is not None:
        _refuse("R:negation-leaf")
    if sliced is not None:
        _refuse("R:negation-sliced")


def plain_route(document: Any, *, qualify_readout=False, qualify_primitive=False, hybrid=False, full_primitive=False, aqft=False,
                leaf=False, sliced=False, designed=False) -> bool:
    """Whether a printed document that names the scratch method is on a route this module prices (the plain coherent band route,
    no other option declared). A route with any option beside the method keeps the refusal it has today."""
    return (method_of(document) == SCRATCH and not (qualify_readout or qualify_primitive or hybrid or full_primitive or aqft or leaf
                                                    or sliced or designed))


def board_set(boards: List[str]) -> List[str]:
    """The boards a scratch-negation request prices: the single-product board of the policy (the full board is refused)."""
    return [b for b in boards if b != "full"]


# ------------------------------------------------------------------------------------------------------- the counts
def scratch_counts(w: int) -> Dict[str, int]:
    """`negateResourcesPreSwap` for a `w`-bit register (Lean `ResourceModel.lean`, natural-number truncation), as gate counts:
    the complement's `w` X, the constant-one register's 2 X, and the Cuccaro modulo adder `cuccaroModAddResources w`."""
    w = int(w)
    sub = lambda a, b: max(0, a - b)
    return {"x": w + sub(2 * w, 6) + 2, "cnot": sub(5 * w, 7), "toffoli": sub(2 * w, 3)}


def scratch_clean_qubits(w: int) -> int:
    """`negateResourcesFor_cleanAnc_scratch` and `negationScratch .scratch w`: the clean qubits a `w`-bit scratch negation holds."""
    return int(w) + 1


def _require_epoch() -> None:
    if epoch_of(epoch.model_of()) != EPOCH:
        _refuse("R:negation-epoch", f"qualified against engine model {EPOCH}; this tree's model is {epoch_of(epoch.model_of())}")


@lru_cache(maxsize=1)
def _scratch_bloq_class():
    """The bloq a scratch negation is priced as: its Lean counts as Toffoli, CNOT and X, exactly the three gates the engine's
    own `NegateW` (oneQubit) is made of, so both are classified by the same `QECGatesCost` and `CNOTCount`."""
    import attrs
    from qualtran import Bloq, QInt, Register, Signature
    from qualtran.bloqs.basic_gates import CNOT, Toffoli, XGate
    from qualtran.resource_counting import BloqCountDictT, SympySymbolAllocator

    @attrs.frozen
    class ScratchNegateW(Bloq):
        W: int

        @property
        def signature(self) -> Signature:
            return Signature([Register("x", QInt(self.W))])

        def build_call_graph(self, ssa: SympySymbolAllocator) -> BloqCountDictT:
            r = scratch_counts(self.W)
            return {b: k for b, k in ((Toffoli(), r["toffoli"]), (CNOT(), r["cnot"]), (XGate(), r["x"])) if k}

        def __str__(self):
            return f"ScratchNegateW({self.W})"

    return ScratchNegateW


@lru_cache(maxsize=None)
def negate_delta(w: int) -> Tuple[Tuple[str, int], ...]:
    """The price of ONE `w`-bit scratch negation less the price of ONE `w`-bit oneQubit negation (the engine's `NegateW`), per
    channel and in `T`. Negative T means the scratch method is cheaper in T."""
    from tcost.bloqs import NegateW
    from .sliced_add_overlay import _cost
    new = dict(_cost(_scratch_bloq_class()(int(w)), "board"))
    out = dict(new)
    for k, v in _cost(NegateW(int(w)), "board"):
        out[k] -= v
    return tuple(out.items())


def _zero() -> Dict[str, int]:
    out = {c: 0 for c in CHANNELS}
    out["T"] = 0
    return out


def _add(acc: Dict[str, int], vec: Any, m: int = 1) -> None:
    for k, v in (vec.items() if isinstance(vec, dict) else vec):
        acc[k] += m * v


# ------------------------------------------------------------------------------------------------------- the board levels
class Level:
    """One recursion level of the single-product board: its index, the negation (child) width, the nodes at this level, the sides,
    and the number of negate ops one node's table makes on one side."""
    __slots__ = ("level", "width", "nodes", "sides", "negates")

    def __init__(self, level, width, nodes, sides, negates):
        self.level, self.width, self.nodes, self.sides, self.negates = level, width, nodes, sides, negates

    @property
    def count(self) -> int:
        return self.nodes * self.sides * self.negates

    def delta(self) -> Dict[str, int]:
        out = _zero()
        if self.negates:
            _add(out, negate_delta(self.width), self.count)
        return out


def board_levels(P: Any, n: int) -> List[Level]:
    """The levels of the single-product board's recursion at width `n` (the engine's `site_engine.policy_view.levels`)."""
    from tcost import tables as tt
    from tcost.bloqs import arity
    sides = arity(P.mode)
    out, w, nodes = [], int(n), 1
    for i, T in enumerate(tt.chain_for(P, n)):
        w2 = int(T.child_width(w, P.widths))
        out.append(Level(i, w2, nodes, sides, sum(1 for op in T.ops if op[0] == "negate")))
        nodes *= tt.point_count(P.mode, T.k)
        w = w2
    return out


def peak_qubits(P: Any, n: int, method: str) -> int:
    """The board's Q under `method`: the operand registers plus the extra qubits live at the circuit's peak
    (`site_engine.frontier._live_peak`, `policy_peak.chain_peak_extra`): a negating table holds `W + 1` clean qubits under scratch."""
    fr = engine.load().frontier
    return int(fr._live_peak(P, int(n), IMPL if method == SCRATCH else "gidney_circuit"))


# ------------------------------------------------------------------------------------------------------- the annotation
QUBITS_SENTENCE = (" Under the scratch negation a negating table holds `W + 1` clean qubits for its negation (ForShor's negationScratch for "
                   "the scratch method, `W` the table's child width) in place of the one qubit stated above, and the peak is computed "
                   "with that scratch.")


def with_qubits_sentence(rule: str) -> str:
    """`rule` (the board's Q rule text) followed by `QUBITS_SENTENCE`, whether the rule ends in a full stop or not."""
    rule = rule.rstrip()
    return (rule if rule.endswith(".") else rule + ".") + QUBITS_SENTENCE


def annotation(source_sha256: str, saved: Dict[str, int], levels: List[Dict[str, Any]], qubits_before: int, qubits_after: int) -> Dict[str, Any]:
    """The evidence block that rides beside the ranked numbers (`panel.scratchNegation`). `deltaT` is the T the method adds to the
    one-qubit price (negative when the method is cheaper); `extraQubits` the qubits it adds to the peak."""
    return {"rule": RULE, "ruleSha256": rule_fingerprint(), "method": SCRATCH, "sourceSha256": source_sha256,
            "deltaT": float(saved["T"]), "deltaToffoli": int(saved["toffoli"] + saved["and"] + saved["cswap"]),
            "deltaClifford": int(saved["clifford"]), "deltaCnot": int(saved["cnot"]),
            "oneQubitQubits": int(qubits_before), "extraQubits": int(qubits_after - qubits_before), "perLevel": levels}


def _rows(levels: List[Level]) -> List[Dict[str, Any]]:
    return [{"level": lv.level, "width": lv.width, "nodes": lv.nodes, "negates": lv.count,
             "deltaT": float(dict(negate_delta(lv.width))["T"] * lv.count), "cleanQubits": scratch_clean_qubits(lv.width)}
            for lv in levels if lv.negates]


# ------------------------------------------------------------------------------------------------------- the board view
def _rebase(old_t: float, rot: int, tpr: float, added: int) -> float:
    """`(base + added) + rot * tpr` for a price whose integer base is recovered from `old_t = base + rot * tpr`."""
    base = round(old_t - rot * tpr)
    return (base + added) + rot * tpr


def _scan_tpr(delta: float, rotations: int) -> float:
    import sto_currency as sc
    return sc.ts_per_rotation(delta, rotations) if rotations else 0


def adjust_view(policy: Any, view: Dict[str, Any], negation: Dict[str, str]) -> Dict[str, Any]:
    """The single-product board view (`site_engine.policy_view.view`) of a band policy (PhaseProduct or PhaseTripleProduct) with
    its negations priced as the scratch method: `T`, `engine2_T`, `agree`, `levels[].T`, `gate_counts`, `t_breakdown`, the
    scanned-width cross-check, the PhaseTripleProduct grid-leaf cross-check, and Q. `view` is changed in place; the annotation is
    returned (and set as `view["scratchNegation"]`). Rotations and every table field are untouched."""
    from . import pp_provider
    _require_epoch()
    source = declared(negation)
    if "scratchNegation" in view:
        raise ValueError("this view is already priced under the scratch negation")
    P = policy.policy if isinstance(policy, pp_provider.BandProvider) else policy
    n = int(view["n"])
    tb = view["t_breakdown"]
    rot = int(view["gate_counts"]["rotation"])
    tpr = tb["ts_per_rotation"]
    levels = board_levels(P, n)
    total = _zero()
    for lv in levels:
        row = view["levels"][lv.level]
        if int(row["child_width"]) != lv.width:
            raise ValueError("the board's levels are not the view's")
        add = lv.delta()
        _add(total, add)
        row["T"] = _rebase(row["T"], int(row["rotations"]), tpr, add["T"])
    t_nonrot = int(tb["t_from_toffoli_class"]) + total["T"]
    tb["t_from_toffoli_class"] = t_nonrot
    tb["t_count"] = t_nonrot + tb["t_from_rotations"]
    old_engine2 = view["engine2_T"]
    view["T"] = tb["t_count"]
    view["engine2_T"] = _rebase(old_engine2, rot, tpr, total["T"])
    view["agree"] = view["engine2_T"] == view["T"]
    view["gate_counts"] = {c: int(v) + (total[c] if c in total else 0) for c, v in view["gate_counts"].items()}
    scan = view.get("scan_cross_check")
    if scan:
        s_tot = _zero()
        for lv in board_levels(P.with_widths("scan"), n):
            _add(s_tot, lv.delta())
        r = int(scan["rotations"])
        s_tpr = _scan_tpr(view["delta"], r)
        scan["T"] = _rebase(scan["T"], r, s_tpr, s_tot["T"])
        scan["engine2_T"] = _rebase(scan["engine2_T"], r, s_tpr, s_tot["T"])
        scan["agree"] = scan["engine2_T"] == scan["T"]
    grid = view.get("grid_leaf_cross_check")
    if grid:
        # the grid-leaf tier prices the same tables with another leaf: the same negations, the same difference
        g_rot = int(grid["rotations"])
        g_tpr = _scan_tpr(view["delta"], g_rot)
        grid["T"] = _rebase(grid["T"], g_rot, g_tpr, total["T"])
        grid["engine2_T"] = _rebase(grid["engine2_T"], g_rot, g_tpr, total["T"])
        grid["toffoli"] = int(grid["toffoli"]) + total["and"] + total["toffoli"] + total["cswap"]
        grid["agree"] = grid["engine2_T"] == grid["T"]
    # the leaf's T is unchanged, its share of the run is not: the engine's own expression, on the new T
    view["leaf_share"] = view["levels"][-1]["T"] / view["T"] if view["T"] else None
    before = int(view["qubits"])
    view["qubits"] = peak_qubits(P, n, SCRATCH)
    view["qubits_rule"] = with_qubits_sentence(view["qubits_rule"])
    view["qubits_qualtran_peak"] = None
    ann = annotation(source, total, _rows(levels), before, view["qubits"])
    view["scratchNegation"] = ann
    return ann


# ------------------------------------------------------------------------------------------------------- the tree route
def tree_scratch(raw: dict, n: int, narrow: bool = True) -> Tuple[Dict[str, int], int]:
    """`(added, extra)` for one signed phase product on two `n`-bit operands under the tree in `raw`, with every negation priced
    as the scratch method: `added`, the channels the method adds to the one-qubit price (`T` included), and `extra`, the extra live
    qubits at the peak. The recursion is `tree_overlay.price_pp`'s (a node: this level's table at the common child width plus each
    explicit child at its checkpoint width; `bands`: the engine's chain from that width), with the scratch of a negating table
    `child + 1` (Lean `TableData.scratch`)."""
    from . import tree_overlay
    from tree_route import narrow as narrowing
    from tree_route.mirror import parse_tree
    e = tree_overlay._eng()
    policy = tree_overlay.policy_of(raw)
    tree = parse_tree(raw["tree"])
    sides = 2
    memo: dict = {}

    def scratch_of(table, child):                            # Lean `TableData.scratch`, under the scratch method
        kinds = {op[0] for op in table.ops}
        return child + 1 if "negate" in kinds else (1 if "addScaled" in kinds else 0)

    def bands_from(w):
        added, levels, nodes = _zero(), [], 1
        while True:
            step = policy.step(w)
            if step is None:
                return added, e.peak.chain_peak_extra(levels, 2, IMPL)
            table, child = step
            negates = sum(1 for op in table.ops if op[0] == "negate")
            if negates:
                _add(added, negate_delta(child), nodes * sides * negates)
            kinds = {op[0] for op in table.ops}
            levels.append((w, table.k, child, "negate" in kinds, "addScaled" in kinds))
            nodes *= 2 * table.k - 1
            w = child

    def walk(node, w):
        key = (node if isinstance(node, str) else id(node), w)
        if key in memo:
            return memo[key]
        if node == "bands":
            result = bands_from(w)
        else:
            table = None
            if node != "leaf":
                _, band, children = node
                if band < len(policy.bands) and len(children) == 2 * policy.bands[band].table.k - 1:
                    table = policy.bands[band].table
                    child = table.child_width(w, "exact")
                    if not child < w:
                        table = None
            if table is None:
                result = (_zero(), 0)
            else:
                added, peak = _zero(), 0
                negates = sum(1 for op in table.ops if op[0] == "negate")
                if negates:
                    _add(added, negate_delta(child), sides * negates)
                widths = narrowing.checkpoint_widths(table, w, w, child) if narrow else [child] * len(children)
                for sub, width in zip(children, widths):
                    a, p = walk(sub, width)
                    _add(added, a)
                    peak = max(peak, p)
                result = (added, 2 * max(0, table.k * child - w) + max(peak, scratch_of(table, child)))
        memo[key] = result
        return result

    return walk(tree, int(n))


def adjust_price_pp(raw: dict, n: int, priced: dict, narrow: bool = True) -> dict:
    """`tree_overlay.price_pp`'s result for a tree that names the scratch method: the same dict, with `t_without_rotations`, each
    row's `T` and `score`, `qubits` and `qubits_extra` priced under the method. `priced` is not modified."""
    import copy
    _require_epoch()
    added, extra = tree_scratch(raw, n, narrow)
    out = copy.deepcopy(priced)
    out["t_without_rotations"] = int(priced["t_without_rotations"]) + added["T"]
    out["qubits_extra"] = extra
    out["qubits"] = 2 * int(n) + extra
    for row, old in zip(out["priced"], priced["priced"]):
        row["t_without_rotations"] = int(old["t_without_rotations"]) + added["T"]
        row["T"] = row["t_without_rotations"] + row["rotations"] * row["ts_per_rotation"]
        row["qubits"] = out["qubits"]
        row["score"] = row["qubits"] * row["T"]
    return out


def adjust_tree_view(raw: dict, view: Dict[str, Any], negation: Dict[str, str]) -> Dict[str, Any]:
    """`tree_view.pp_view`'s view of a tree that names the scratch method. `pp_view` has already priced `engine2_T`, `qubits` and
    `tree_price` through `tree_overlay.price_pp`, which prices the method; what is still the one-qubit price is the counts it sums
    node by node: `T`, `gate_counts`, `t_breakdown`, `leaf_share` and the depth rows. They are priced here from the same walk, with
    each negating node's difference added to the node's own counts, through the same currency function `pp_view` calls."""
    from collections import Counter
    from . import tree_view
    import sto_currency as currency
    _require_epoch()
    source = declared(negation)
    n = int(view["n"])
    delta = view["delta"]
    _, calls = tree_view.walk(raw, n)
    added = _zero()
    by_depth: Dict[int, Counter] = {}
    negs_at: Dict[int, int] = {}
    leaf_counts: Counter = Counter()
    total: Counter = Counter()
    for call in calls:
        counts = Counter({k: int(v) for k, v in call[-1].items()})
        if call[0] == "node":
            table, child = call[4], int(call[5])
            negates = sum(1 for op in table.ops if op[0] == "negate")
            if negates:
                _add(added, negate_delta(child), 2 * negates)
                step = dict(negate_delta(child))
                for k in CHANNELS:
                    counts[k] += 2 * negates * step[k]
                negs_at[call[1]] = negs_at.get(call[1], 0) + 2 * negates
        else:
            leaf_counts.update(counts)
        by_depth.setdefault(call[1], Counter()).update(counts)
        total.update(counts)
    total = {k: int(v) for k, v in total.items()}
    t = currency.t_count(total, delta=delta)
    eps = t["rotation_eps"]

    def t_of(counts):
        if not total.get("rotation"):
            return currency.t_count(dict(counts), delta=delta)["t_count"]
        return currency.t_count(dict(counts), eps=eps)["t_count"]

    for row in view["levels"]:
        row["T"] = t_of({k: int(v) for k, v in by_depth[row["level"]].items()})
    view["gate_counts"] = total
    view["t_breakdown"] = t
    view["T"] = t["t_count"]
    view["leaf_share"] = (t_of({k: int(v) for k, v in leaf_counts.items()}) / t["t_count"] if t["t_count"] else 0.0)
    view["agree"] = abs(view["T"] - view["engine2_T"]) <= 1e-9 * max(1.0, view["T"])
    view["qubits_rule"] = with_qubits_sentence(view["qubits_rule"])
    view["qubits_rule_band"] = with_qubits_sentence(view["qubits_rule_band"])      # the panel's own Q rule (`tree_view.tree_panel`)
    # `price_pp` priced Q under the method; the one-qubit Q it replaced is recomputed for the annotation
    _, extra = tree_scratch(raw, n)
    rows = [{"level": d, "negates": c} for d, c in sorted(negs_at.items())]
    ann = annotation(source, added, rows, 2 * n + _one_qubit_extra(raw, n), 2 * n + extra)
    view["scratchNegation"] = ann
    return ann


def _one_qubit_extra(raw: dict, n: int) -> int:
    """The extra live qubits of the same tree under the one-qubit negation (the price `tree_overlay.price_pp` gives without the method)."""
    from . import tree_overlay
    plain = dict(raw, scratch_negation=False)
    return int(tree_overlay.price_pp(plain, n, [0.01])["qubits_extra"])


# ------------------------------------------------------------------------------------------------------- the archive key
NEGATION_KEY = "scratch"


def blocks(priced: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """The `scratchNegation` annotations of a request's priced panels, in order (`panel.scratchNegation`)."""
    out = []
    for p in priced:
        block = (p.get("panel") or {}).get("scratchNegation")
        if block is not None:
            out.append(block)
    return out


def archive_negation_of(priced: List[Dict[str, Any]]) -> Optional[str]:
    """The archive index key of a request's negation style (`archive.negation`), derived from the priced panels so it cannot name a
    style no panel was priced with: None when no panel carries the annotation (the default price, no key), `"scratch"` when every
    panel does, all naming one source. Raises `ValueError`."""
    found = blocks(priced)
    if not found:
        return None
    if len(found) != len(priced):
        _refuse("R:negation-panels")
    if any(not isinstance(b, dict) or b.get("method") != SCRATCH or not isinstance(b.get("sourceSha256"), str) for b in found):
        _refuse("R:negation-form", "a panel's annotation does not name the scratch method and a source sha256")
    if len({b["sourceSha256"] for b in found}) != 1:
        _refuse("R:negation-source")
    return NEGATION_KEY


def check_archive_negation(request: Dict[str, Any]) -> None:
    """A whole request's `archive.negation` against its priced panels: present exactly when every panel carries the annotation, and equal
    to `"scratch"`; a request without the annotation carries no key. Raises `ValueError`."""
    key = request.get("archive", {}).get("negation")
    derived = archive_negation_of(request.get("priced", []))
    if derived is None:
        if key is not None:
            raise ValueError("the archive records a negation style that no priced panel carries")
        return
    if key is None:
        raise ValueError("a scratch-negation row needs its archive index key (archive.negation)")
    if key != derived:
        raise ValueError("the archive index key is not the negation style the panels were priced with")
