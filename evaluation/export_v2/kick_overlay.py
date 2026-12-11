"""The selective kick (`phase_product.step2|step4 = {"backend": "selective_kick", "max_gradient_bits": b}`) priced on the full
order-finding board, on the frozen engine, ON TOP of the run's own measured price.

This module does not grant publication authority by itself, and it is NOT an epoch input (it lives in `export_v2` for the
reason `phase_overlay` does). It edits no other module: `phase_overlay`, `leaf_census`, `readout_overlay`, `qft_overlay` and
`mapping` are imported and reused, never edited, so every price without a kick keeps its bytes and every rule fingerprint keeps
its value. The engine is read, never edited (`catalysis/spec.py` `catalyst_prep_T`, `catalysis/catalyst.py`
`ctrl_add_const_ands`, the `SignedProduct` shell through `phase_overlay._leaf_costs`).

THE DEFINITION (ForShor `PhaseBackend.selectiveKick`, definition A). At each product leaf of an uncontrolled, fixed-coefficient
Step 2 or Step 4 product, a product-bit turn that lies within the site's Ross-Selinger allowance of a dyadic grid point of at most
`maxGradientBits` bits is applied as a constant add into a shared phase gradient instead of a synthesised rotation; every other
turn keeps its rotation. Steps 1 and 5 are not in scope (controlled, round-dependent angles).

THE EXACT PER-LEAF RULE (`classify_leaf`, no sampling: the turns are the pinned instance's, `leaf_census`). A leaf is lx x lz, n =
lx + lz product bits. Bit i has the turn t_i = frac(tau w_i), w_i = 2^i (the top bit -2^(n-1)). With eps0 the run's per-rotation
tolerance (`readout_overlay.project`'s `eps`) and rate its T per rotation:

  * identity   t_i = 0: the rotation is not applied, no gradient is used, T 0;
  * a kick     the smallest b' <= maxGradientBits for which a b'-bit grid point k / 2^b' lies at turn distance d with
               2 sin(pi d) <= eps0 (the operator-norm deviation of that rotation, never above its allowance), and
               kickT(b') = 4 (b' - 1) < rate (the engine's `ctrl_add_const_ands(b', k) = b' - 1` Ands at 4 T; a kick that
               does not beat the rotation is not taken). The deviation e_i = 2 sin(pi d) is charged to the ledger;
  * otherwise  the bit keeps its Ross-Selinger rotation at eps0.
A turn of resolution s <= 3 is kicked like any other (the gradient route), not priced as a Clifford+T gate.

THE PRICE (K the gradient kicks, I the identity turns, both over every call of the step):

    T  =  base T  -  (K + I) rate  +  sum over kicks 4 (b' - 1)  +  prepT  +  sum over kicking leaves, over calls (shell T - board T)

    shell    a leaf that takes at least one gradient kick runs inside the `SignedProduct` shell (`KickShell.signedProduct`: the
             board's own leaf product is not offered for kicks), replacing the board leaf's product arithmetic, as the catalytic
             steps' leaf does (`phase_overlay`); a leaf with no gradient kick keeps the board's arithmetic;
    prepT    the gradient |Phi_g> of g = the widest kick's b' qubits, prepared once: `catalyst_prep_T(g, prepBudget)`,
             (g - 3) Ross-Selinger rotations and 1 T (0 when no gradient kick is taken; g <= 3 needs no rotation).

THE ERROR LEDGER. Nothing is re-divided (the rule of `fallback_overlay`): every remaining rotation keeps eps0. A kicked or
identity site gave up its allowance eps0 and spends its deviation e_i instead; what is left, S = (K + I) eps0 - sum e_i, is the
gradient's preparation budget (prepBudget = S when g >= 4), so

    sum e_i  +  prepBudget  +  (R - K - I) eps0   =   R eps0   =   the synthesis pool,

an equality, never an excess. A kick whose deviation equals its allowance leaves no budget for a preparation that needs one: the
price is refused (`R:kick-ledger`).

THE QUBITS. The gradient register g qubits live for the whole run (the catalytic families' convention, `qft_overlay`'s
`catalystQubits`). A kicking leaf's live qubits above its operands are n + max(2 lz + 1, g - 2) (the catalytic leaf's, with q = 0:
the product, then the larger of the shell's workspace and a kick's g - 2 carries), added to its step's phase on the run's live-qubit
timeline (`qft_overlay.site_excess(leaf=)`), so Q rises only where a charged phase becomes the peak. With no gradient kick nothing is
added.

WHAT THE BOARD INSTANCE SAYS. On the pinned 2048-bit instance every product-bit turn is N odd / 2^S times a Toom-Cook path weight
(resolution at least 839), so no turn is an identity or exact short one; the kicks are chance near-grid hits (about 5e-4 per
bit). The block says so: `exactShortTurns` and `identityTurns` are carried beside the near-grid kicks.

REFUSED BY NAME (the kick is priced beside the measured readout only): a kick beside a synthesis method (`-method`), a QFT design, a catalytic
step, a leaf, a primitive, an approximate-QFT driver, the HRS-PP-hybrid or the sliced adder (`-design`), the coherent readout or
another delta (`-route`), a PhaseTripleProduct policy (`-ptp`).

Fail closed: every refusal is a `KickRefused` (a `ValueError`) whose message starts with its class (`CLASS` + suffix).
"""
from __future__ import annotations

import json
import math
from collections import Counter
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from . import engine, epoch
from .canon import epoch_of
from .mapping import DESIGN_DELTA, DELTA_VALUES

EPOCH = "ab1f8887b1b50e56"
RULE = "selective-kick-v1"
#: THE NAME, held once per layer: the compiled backend label (the Lean `FullRunDesign.jsonWithKicks`), the body key of the bits.
BACKEND = "selective_kick"
BITS_KEY = "max_gradient_bits"
LABEL = "selective kick"
CLASS = "R:" + "kick"            # the stem of the refusal ids
PRICE_SCHEMA = "forshor.kick-price/v1"
KICK_STEPS = ("step2", "step4")
#: The steps of the design body (`full_run_design.PHASE_STEPS`); a kick on step1 or step5 is out of scope.
ALL_STEPS = ("step1", "step2", "step4", "step5")
#: Offered range of `maxGradientBits` (Lean `kickBitsOffered`).
MIN_BITS, MAX_BITS, DEFAULT_BITS = 4, 32, 32
#: The step's phase on the engine's eight-phase live-qubit timeline (`phase_overlay.STEP_PHASE`).
STEP_PHASE = {"step2": 3, "step4": 6}
#: The ids, spelled out (the pack's completeness check reads the code for them): R:kick-malformed, R:kick-step, R:kick-bits,
#: R:kick-route, R:kick-design, R:kick-method, R:kick-ptp, R:kick-census, R:kick-qubits, R:kick-ledger.
REFUSAL_CLASSES = tuple(f"{CLASS}-{s}" for s in (
    "malformed", "step", "bits", "route", "design", "method", "ptp", "census", "qubits", "ledger"))
#: The labels of the two published rules (the site's records take a label that starts with a letter, not prose).
QUBIT_RULE = "gradient_register_plus_kicking_leaf_transient"
LEDGER_RULE = "freed_allowance_funds_gradient_preparation"


class KickRefused(ValueError):
    """A selective kick this module will not bind or price; its message starts with its refusal class."""

    @property
    def cls(self) -> str:
        return str(self).split(": ", 1)[0]


def refuse(cls: str, why: str):
    raise KickRefused(f"{cls}: {why}")


def need(condition, cls: str, why: str) -> None:
    if not condition:
        refuse(cls, why)


def _need(cls: str):
    def check(condition, why):
        need(condition, f"{CLASS}-{cls}", why)
    return check


def rule_fingerprint() -> str:
    """This rule's identity: these bytes and the catalytic steps' (which cover the leaf census, the pinned instance, the CMA
    leaf and the enumeration)."""
    from . import phase_overlay
    h = sha256(Path(__file__).read_bytes())
    h.update(b"\0phase_overlay\0")
    h.update(phase_overlay.rule_fingerprint().encode())
    return h.hexdigest()


# ============================================================================ the declaration
def is_kick(value: Any) -> bool:
    """Whether a compiled step value names this backend (its other fields are `parse_kick`'s to check)."""
    return isinstance(value, dict) and value.get("backend") == BACKEND


def parse_kick(step: str, value: Any) -> int:
    """`maxGradientBits` of one compiled step value, exactly `{"backend": "selective_kick", "max_gradient_bits": b}` with b an
    integer in 4..32 on Step 2 or Step 4, or refuse by name."""
    need(step in ALL_STEPS, f"{CLASS}-malformed", f"{step!r} is not a phase-product step")
    need(step in KICK_STEPS, f"{CLASS}-step",
         f"a {LABEL} is offered on Step 2 and Step 4 (uncontrolled, fixed-coefficient products); {step} is controlled with "
         "round-dependent angles")
    need(isinstance(value, dict) and set(value) == {"backend", BITS_KEY} and value["backend"] == BACKEND, f"{CLASS}-malformed",
         f"a {LABEL} on {step} carries exactly backend and {BITS_KEY}, not {value!r}")
    bits = value[BITS_KEY]
    need(type(bits) is int and MIN_BITS <= bits <= MAX_BITS, f"{CLASS}-bits",
         f"maxGradientBits on {step} is {bits!r}: a {LABEL} is offered with {MIN_BITS} to {MAX_BITS} gradient bits")
    return bits


def split_kicks(selection: Any) -> Tuple[Any, Dict[str, int]]:
    """`(selection without its kick steps, {step: maxGradientBits})` for a raw compiled `submitted_full_run` selection. Nothing else
    is touched; a selection with no kick is returned itself."""
    import copy
    body = selection.get("design") if isinstance(selection, dict) else None
    pp = body.get("phase_product") if isinstance(body, dict) else None
    if not isinstance(pp, dict):
        return selection, {}
    kicks = {}
    for step in ALL_STEPS:
        if step in pp and is_kick(pp[step]):
            kicks[step] = parse_kick(step, pp[step])
    for step, value in pp.items():
        need(not is_kick(value) or step in ALL_STEPS, f"{CLASS}-malformed", f"{step!r} is not a phase-product step")
    if not kicks:
        return selection, {}
    out = copy.deepcopy(selection)
    inner = out["design"]
    for step in kicks:
        del inner["phase_product"][step]
    if not inner["phase_product"]:
        del inner["phase_product"]
    return out, kicks


def kicks_of_document(printed: Any) -> Dict[str, int]:
    """The kicks a compiled export names (`{}` for none)."""
    sel = printed.get("submitted_full_run") if isinstance(printed, dict) else None
    return split_kicks(sel)[1]


def selection_of_kicks(kicks: Dict[str, int]) -> Dict[str, Any]:
    """The compiled body the Lean serializer prints for these kicks (`FullRunDesign.jsonWithKicks`), for the tests."""
    return {"schema": "forshor.full-run-selection/v1",
            "design": {"schema": "forshor.design-local/v1",
                       "phase_product": {s: {"backend": BACKEND, BITS_KEY: kicks[s]} for s in ALL_STEPS if s in kicks}, "qft": {}}}


# ============================================================================ the exact per-leaf rule
def kick_t(bits: int) -> int:
    """T of a constant add of a `bits`-bit dyadic into the gradient: `bits - 1` Ands at 4 T (engine `ctrl_add_const_ands`);
    nothing for the identity (0 bits)."""
    return 0 if bits == 0 else 4 * (bits - 1)


def turn_of_bit(tau: Fraction, width: int, bit: int) -> Fraction:
    """The turn of product bit `bit` of a width-bit two's-complement product: frac(tau w_bit), the top bit's weight negative."""
    w = -(1 << bit) if bit == width - 1 else (1 << bit)
    return (tau * w) % 1


def resolution(t: Fraction) -> Optional[int]:
    """s with t = odd / 2^s (0 for the identity), or None when an odd prime divides the denominator."""
    if t == 0:
        return 0
    d = t.denominator
    return d.bit_length() - 1 if d & (d - 1) == 0 else None


def _deviation(d: Fraction) -> float:
    """The operator-norm deviation 2 sin(pi d) of a rotation that is off by a turn distance d."""
    return 2.0 * math.sin(math.pi * float(d))


def nearest_grid(t: Fraction, cap: int, eps0: float) -> Optional[Tuple[int, float]]:
    """`(b', deviation)` for the smallest b' <= cap with t within eps0 of a b'-bit grid point, or None. The identity is
    `(0, 0.0)`; an exactly dyadic turn of resolution s <= cap is `(s, 0.0)`."""
    if t == 0:
        return 0, 0.0
    s = resolution(t)
    if s is not None and s <= cap:
        return s, 0.0
    if s is None:
        for bp in range(1, cap + 1):
            scaled = t * (1 << bp)
            frac = scaled - math.floor(scaled)
            d = min(frac, 1 - frac) / (1 << bp)
            e = _deviation(d)
            if e <= eps0:
                return bp, e
        return None
    p = t.numerator
    # the tolerance, in turns: asin(eps0 / 2) / pi, taken down at 2^-80 so the integer test never rounds into the allowance
    dmax = int(math.asin(eps0 / 2.0) / math.pi * (1 << 80))
    for bp in range(1, cap + 1):
        m = 1 << (s - bp)
        r = p & (m - 1)
        x = min(r, m - r)
        ok = (x << (80 - s) <= dmax) if s <= 80 else (x <= (dmax << (s - 80)))
        if ok:
            e = _deviation(Fraction(x, 1 << s))
            if e <= eps0:
                return bp, e
    return None


def classify_leaf(tau: Fraction, lx: int, lz: int, cap: int, eps0: float, rate: float) -> Dict[str, Any]:
    """The exact classification of one leaf's n = lx + lz product-bit turns, per call:
    `{"identity", "exact", "near", "keep", "kicks": [(b', e)...], "maxBits", "deviation"}`.
    A kick is taken only when `kick_t(b') < rate`; the identity always."""
    n = lx + lz
    identity = exact = near = keep = 0
    kicks: List[Tuple[int, float]] = []
    for bit in range(n):
        t = turn_of_bit(tau, n, bit)
        hit = nearest_grid(t, cap, eps0)
        if hit is None:
            keep += 1
            continue
        bp, e = hit
        if bp == 0:
            identity += 1
        elif kick_t(bp) < rate:
            kicks.append((bp, e))
            if e == 0.0:
                exact += 1
            else:
                near += 1
        else:
            keep += 1
    return {"identity": identity, "exact": exact, "near": near, "keep": keep, "kicks": kicks,
            "maxBits": max((b for b, _ in kicks), default=0), "deviation": sum(e for _, e in kicks)}


def price_steps(steps: Dict[str, Dict[str, Any]], *, eps0: float, rate: float, rotations: int,
                shell_costs: Callable[[int, int], Tuple[int, int]], prep_T: Callable[[int, float], float]) -> Dict[str, Any]:
    """The kick's price from the exact enumeration, with nothing from the engine but its two callables, so a constructed
    instance exercises it.

    `steps` is `{step: {"cap": maxGradientBits, "calls": c, "leaves": [(tau, lx, lz, mult)...]}}` (the leaves one call makes).
    Returns the totals (every call counted) and the per-step records."""
    sums = Counter()
    deviation = 0.0
    g = 0
    records: Dict[str, Dict[str, Any]] = {}
    leaf_charge: Dict[str, Tuple[int, int]] = {}      # step -> (n, lz) of the widest kicking leaf
    for step, s in steps.items():
        calls, cap = int(s["calls"]), int(s["cap"])
        c = Counter()
        dev_step = 0.0
        step_g = 0
        res_min: Optional[int] = None
        wide = (0, 0)
        for tau, lx, lz, mult in s["leaves"]:
            cl = classify_leaf(Fraction(tau), lx, lz, cap, eps0, rate)
            n = lx + lz
            c["bits"] += n * mult
            c["identity"] += cl["identity"] * mult
            c["exact"] += cl["exact"] * mult
            c["near"] += cl["near"] * mult
            c["keep"] += cl["keep"] * mult
            dev_step += cl["deviation"] * mult
            if cl["kicks"]:
                shell, board = shell_costs(lx, lz)
                c["kickingLeaves"] += mult
                c["shellDeltaT"] += mult * (shell - board)
                c["kickT"] += mult * sum(kick_t(b) for b, _ in cl["kicks"])
                step_g = max(step_g, cl["maxBits"])
                if (lx + lz, lz) > wide:
                    wide = (lx + lz, lz)
            for bit in range(n):
                r = resolution(turn_of_bit(Fraction(tau), n, bit))
                if r is not None and r > 0 and (res_min is None or r < res_min):
                    res_min = r
        kicks = c["exact"] + c["near"]
        records[step] = {"maxGradientBits": cap, "calls": calls, "leavesPerCall": sum(m for *_x, m in s["leaves"]),
                         "bitsPerCall": int(c["bits"]), "identityTurns": int(c["identity"]) * calls,
                         "exactShortTurns": int(c["exact"]) * calls, "nearGridKicks": int(c["near"]) * calls,
                         "kicks": int(kicks) * calls, "keptRotations": int(c["keep"]) * calls,
                         "kickingLeaves": int(c["kickingLeaves"]) * calls, "widestKickBits": step_g,
                         "minResolution": res_min, "kickT": int(c["kickT"]) * calls,
                         "shellDeltaT": int(c["shellDeltaT"]) * calls, "deviation": dev_step * calls}
        sums.update({k: records[step][k] for k in ("identityTurns", "exactShortTurns", "nearGridKicks", "kicks", "kickingLeaves",
                                                  "kickT", "shellDeltaT")})
        deviation += dev_step * calls
        g = max(g, step_g)
        if c["kickingLeaves"]:
            leaf_charge[step] = wide
    k_total, i_total = int(sums["kicks"]), int(sums["identityTurns"])
    freed = (k_total + i_total) * eps0 - deviation
    prep_budget = freed if g >= 4 else 0.0
    need(freed >= 0 and (g < 4 or prep_budget > 0), f"{CLASS}-ledger",
         f"the kicked sites' deviations use their whole allowance, so the gradient's preparation has no budget")
    prep = float(prep_T(g, prep_budget)) if k_total else 0.0
    saved = (k_total + i_total) * rate
    delta_t = -saved + sums["kickT"] + prep + sums["shellDeltaT"]
    return {"steps": records, "kicks": k_total, "identityTurns": i_total, "exactShortTurns": int(sums["exactShortTurns"]),
            "nearGridKicks": int(sums["nearGridKicks"]), "kickingLeaves": int(sums["kickingLeaves"]),
            "gradientBits": g if k_total else 0, "deviation": deviation, "freedAllowance": freed,
            "prepBudget": prep_budget if k_total else 0.0, "prepT": prep, "rotationsSaved": k_total + i_total,
            "rotationsKept": int(rotations) - k_total - i_total, "rotationSavedT": saved, "kickT": int(sums["kickT"]),
            "shellDeltaT": int(sums["shellDeltaT"]), "deltaT": delta_t, "leafCharge": leaf_charge}


# ============================================================================ the full order-finding board
def _fl_check(full) -> None:
    need(epoch_of(epoch.model_of()) == EPOCH, f"{CLASS}-route", f"the {LABEL} rule is qualified against engine model {EPOCH} only")
    fa = engine.load().fullalg
    need(full.get("n") == fa.HERO_N and full.get("width_rule") == "exact" and full.get("delta") == DELTA_VALUES[DESIGN_DELTA]
         and full.get("negate") == fa.HEADLINE.negate, f"{CLASS}-route",
         f"a {LABEL} is priced on the exact reference run at n = {fa.HERO_N}, delta {DESIGN_DELTA} only")


def check_beside(*, sliced=None, leaf=None, full_primitive=None, hybrid=None, aqft=None, fallback=None, design=None,
                 measured: bool = False) -> None:
    """The pairs a kick is not priced with, refused by name before anything is priced (the same ids as `_check_run`)."""
    need(measured, f"{CLASS}-route", f"a {LABEL} is priced beside the semiclassical readout (the measured run) only")
    need(sliced is None, f"{CLASS}-design", f"a {LABEL} beside the bit-sliced adder is not priced")
    need(leaf is None and full_primitive is None, f"{CLASS}-design", f"a {LABEL} beside a PhaseProduct leaf or a full-board primitive is not priced")
    need(hybrid is None and aqft is None, f"{CLASS}-design",
         f"a {LABEL} beside the HRS-PP-hybrid or an approximate-QFT driver is not priced")
    need(not design, f"{CLASS}-design", f"a {LABEL} beside a QFT design (a catalytic or approximate family, or a catalytic step) is not priced")
    need(not fallback, f"{CLASS}-method", f"a {LABEL} beside a synthesis method is not priced")


def _check_run(full, view_full, *, measured, design, hybrid, fallback, aqft, kick_steps) -> None:
    _fl_check(full)
    need(measured and "readout" in view_full, f"{CLASS}-route",
         f"a {LABEL} is priced beside the semiclassical readout (the measured run) only")
    need(hybrid is None and "hybrid" not in view_full, f"{CLASS}-design", f"a {LABEL} beside the HRS-PP-hybrid is not priced")
    need(aqft is None and "aqft" not in view_full, f"{CLASS}-design", f"a {LABEL} beside an approximate-QFT driver is not priced")
    need(not design and "qft" not in view_full and "readoutQft" not in view_full, f"{CLASS}-design",
         f"a {LABEL} beside a QFT design (a catalytic or approximate family, or a catalytic step) is not priced")
    need(not fallback and "expected" not in view_full, f"{CLASS}-method",
         f"a {LABEL} beside a synthesis method (global, a family's or a step's) is not priced: the methods price the rotations "
         "a kick does not take, and the pair is not composed")
    for key in ("primitive", "leaf", "slicedAdd", "kick"):
        need(key not in view_full, f"{CLASS}-design", f"a {LABEL} beside a {key} block is not priced")
    need(set(kick_steps) <= set(KICK_STEPS) and kick_steps, f"{CLASS}-step", f"a {LABEL} is on Step 2 or Step 4")


def _ranked_base(view_full) -> Dict[str, Any]:
    from . import mapping
    return mapping.ranked_price_of({k: v for k, v in view_full.items() if k != "kick"})


def _site_qubits(P, full, rm, leaf_charge: Dict[str, Tuple[int, int]], g: int) -> Tuple[int, Dict[int, int]]:
    """(extra qubits the charged phases add to the run's peak, {phase: charge}): `qft_overlay.site_excess` on the run's live-qubit
    timeline, each kicking step's phase raised by its widest kicking leaf's live qubits above its operands."""
    from . import qft_overlay
    fa = engine.load().fullalg
    sites = qft_overlay._site_extras(fa, P, full, True)
    charges = {STEP_PHASE[s]: n + max(2 * lz + 1, g - 2) for s, (n, lz) in leaf_charge.items()}
    with_leaf = qft_overlay.site_excess(sites, int(rm["peakExtra"]), {}, _need("qubits"), leaf=charges)
    without = qft_overlay.site_excess(sites, int(rm["peakExtra"]), {}, _need("qubits"), leaf={})
    return int(with_leaf - without), charges


def _shell_costs(lx: int, lz: int) -> Tuple[int, int]:
    from . import phase_overlay as po
    return po._leaf_costs(lx, lz, False, lambda ok, why: need(ok, f"{CLASS}-census", why))


def _prep_t(b: int, budget: float) -> float:
    engine.load()
    from l2q_full.catalysis.spec import catalyst_prep_T
    return float(catalyst_prep_T(b, float(budget)))


def census_steps(P, full, kicks: Dict[str, int], *, rm=None) -> Dict[str, Dict[str, Any]]:
    """The leaves of every kicked step on the pinned instance: `{step: {"cap", "calls", "leaves"}}`, checked against the
    step's rotation sites (`sites == calls x sum (lx + lz) mult`) and its part in the coherent result."""
    from . import leaf_census as lc
    inst = lc.board_instance()
    out = {}
    for step, cap in kicks.items():
        c = lc.leaf_census(P, full, step, inst)
        need(c.shared is not None, f"{CLASS}-census", f"{step} has no shared leaf census")
        leaves = [(x.tau, int(x.lx), int(x.lz), int(x.mult)) for x in c.shared]
        sites = sum((lx + lz) * m for _t, lx, lz, m in leaves) * int(c.calls)
        need(sites == int(c.sites), f"{CLASS}-census", f"{step}: its leaves hold {sites} rotation sites, the census says {c.sites}")
        row = lc.part_of(full, step)
        need(int(row["rotations"]) == sites, f"{CLASS}-census",
             f"{step}: its leaves hold {sites} rotation sites, but the coherent part has {row['rotations']}")
        out[step] = {"cap": int(cap), "calls": int(c.calls), "leaves": leaves}
    return out


def price_full(P, full, view_full, kick: Dict[str, int], *, measured: bool = False, design=None, hybrid=None, fallback=None,
               aqft=None) -> Dict[str, Any]:
    """The `fullRun["kick"]` block of the kicks `kick` (`{step: maxGradientBits}`) on the measured reference run, on top of the
    run's own ranked price."""
    need(isinstance(kick, dict) and kick, f"{CLASS}-malformed", "a kick declaration names a step")
    kicks = {}
    for s, b in kick.items():
        kicks[s] = parse_kick(s, {"backend": BACKEND, BITS_KEY: b})
    _check_run(full, view_full, measured=measured, design=design, hybrid=hybrid, fallback=fallback, aqft=aqft, kick_steps=kicks)
    from . import readout_overlay
    rm = readout_overlay.project(P, full)
    eps0, rate, rotations = float(rm["eps"]), float(rm["tPerRotation"]), int(rm["rotations"])
    base = dict(_ranked_base(view_full))
    need(int(base["qubits"]) == int(rm["qubits"]) and abs(float(base["T"]) - float(rm["T"])) <= 1e-6 * float(rm["T"]), f"{CLASS}-route",
         "the run's ranked price is not the measured readout's")
    steps = census_steps(P, full, kicks, rm=rm)
    price = price_steps(steps, eps0=eps0, rate=rate, rotations=rotations, shell_costs=_shell_costs, prep_T=_prep_t)
    extra, charges = (_site_qubits(P, full, rm, price["leafCharge"], price["gradientBits"]) if price["kicks"] else (0, {}))
    gradient = price["gradientBits"]
    qubits = int(base["qubits"]) + gradient + extra
    ranked = float(base["T"]) + price["deltaT"]
    need(ranked > 0, f"{CLASS}-census", f"the kick's T {ranked!r} is not a positive count")
    return {"schema": PRICE_SCHEMA, "rule": RULE, "rankedT": ranked, "tKind": "deterministic", "qubits": qubits,
            "params": {"route": "reference-measured", "baseT": float(base["T"]), "baseQubits": int(base["qubits"]),
                       "eps0": eps0, "ratePerRotation": rate, "rotations": rotations,
                       **{k: price[k] for k in ("kicks", "identityTurns", "exactShortTurns", "nearGridKicks", "kickingLeaves",
                                                "gradientBits", "prepT", "prepBudget", "freedAllowance", "deviation",
                                                "rotationsSaved", "rotationsKept", "rotationSavedT", "kickT", "shellDeltaT",
                                                "deltaT")},
                       "gradientQubits": gradient, "peakExtraQubits": extra, "qubitRule": QUBIT_RULE,
                       "ruleSha256": f"sha256:{rule_fingerprint()}"},
            "ledger": {"rule": LEDGER_RULE, "pool": rotations * eps0, "spent": price["deviation"] + price["prepBudget"]
                       + price["rotationsKept"] * eps0},
            "steps": {s: {k: v for k, v in r.items()} for s, r in price["steps"].items()},
            "charges": {f"phase{p}": int(c) for p, c in charges.items()}}


def project_full(P, full, view_full, kick, **kw) -> Dict[str, Any]:
    return json.loads(json.dumps(price_full(P, full, view_full, kick, **kw)))
