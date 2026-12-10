"""The signed-product leaf (`signed_product_leaf`) priced on the PhaseProduct board and on the full order-finding board, on the
frozen engine, ON TOP of the run's own price.

This module does not grant publication authority by itself, and it is NOT an epoch input (it lives in `export_v2` for the
reason `full_leaf_overlay` does). It edits no other module: `full_leaf_overlay`, `phase_overlay`, `leaf_census`, `pp_cma`,
`qft_overlay`, `hybrid_census` and `mapping` are imported and reused, never edited, so every price without this leaf keeps its
bytes and every rule fingerprint keeps its value. The engine is read, never edited: the board leaf stays what the engine's
three definitions of it say (`ProductPhaseLeaf`, `CProductPhaseLeaf`, `tcost.product_leaf_callees`,
`forshor_qualtran.leaf_callees`); the shell is priced as the in-epoch bloq `SignedProduct` through `phase_overlay._leaf_costs`.

THE PRICE. The leaf replaces the board's leaf product arithmetic at EVERY PhaseProduct leaf site and nothing else: the
rotations (their number, the per-rotation tolerance, the pool, the ledger) and every method the rest of the policy names are the
run's own. So

    T  =  the run's ranked T  +  sum over sites, over shapes (lx, lz) with m leaves per call and c calls,
                                 m c (T_shell(lx, lz) - T_board(lx, lz))                 (each difference is negative)

with the engine's own `split` for both numbers (`signed_product_leaf.leaf_costs`; 24 w - 16 apart on a w x w leaf). SITES, as
`full_leaf_overlay` names them for the reference run: the Step 1 / 2 / 4 / 5 products (`leaf_census`) and every native QFT
twiddle product (`PolicyQFT`'s `phase_product(v//2 + 1, v - v//2 + 1)`, the four families; the exponent QFT only on the coherent
run); and beside the HRS-PP-hybrid the census rows `qft`, `scaled_qft`, `approx_qft`, `(c)phase_product` and the balanced
products, and the coherent exponent IQFT. NOT sites (no leaf product there): a designed QFT family's own construction, the
hybrid's phase gradients and `leading_qft`. On the PhaseProduct board the sites are the leaves of the one product
(`pp_cma.pp_board_inputs`).

THE QUBITS (decision D2). Each shell leaf is charged `signed_product_leaf.shell_qubit_charge(lx, lz)` extra qubits (2 w + 1 on a w x w leaf),
live while it runs; a phase's charge is its largest leaf's; the charge is added to that phase on the run's own live-qubit
timeline and the run's Q rises only if a charged phase becomes the peak (`qft_overlay.site_excess(leaf=)` on the reference run,
the hybrid's `designedTerms` and the exponent QFT beside it, the standalone serial layout's `paths` on the PhaseProduct board).

REFUSED BY NAME (the leaf is priced on the reference multiplication and the HRS-PP-hybrid only): a catalytic phase-product step (`-design`; it already takes the
shell with its own gradient), an approximate-QFT driver (`-aqft`), a PhaseTripleProduct run (`-ptp`), another leaf or a
primitive beside it (`-twice`).

Fail closed: every refusal is a `phase_leaf.LeafRefused` whose message starts with its class (`signed_product_leaf.CLASS`).
"""
from __future__ import annotations

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Optional

from . import engine, epoch, phase_leaf, signed_product_leaf as spl
from .canon import epoch_of
from .mapping import DELTA_VALUES, DESIGN_DELTA
from .phase_leaf import need, refuse

EPOCH = "ab1f8887b1b50e56"
RULE = "signed-product-leaf-v1"
CLASS = spl.CLASS
STEPS = ("step1", "step2", "step4", "step5")
# The two rules are LABELS in the published block (the site's leaf records take a label that starts with a letter, not prose).
# What they say: QUBIT_RULE -- each shell leaf adds its qubits above the board leaf it replaces (2 w + 1 on a w x w leaf; the board's Q
# gives its own leaf none); a phase's charge is its largest leaf's, added to that phase's live qubits, and Q rises only if a charged
# phase becomes the peak. LEDGER_RULE -- the rotations, their tolerance, the pool and every method are the run's own.
QUBIT_RULE = "largest_leaf_charge_per_phase"
LEDGER_RULE = "run_ledger_unchanged"


def rule_fingerprint() -> str:
    h = sha256(Path(__file__).read_bytes())
    h.update(f"\0{'signed_product_leaf.py'}\0".encode())
    h.update((Path(__file__).parent / "signed_product_leaf.py").read_bytes())
    return h.hexdigest()


def _need(cls: str):
    def check(condition, why):
        need(condition, f"{CLASS}-{cls}", why)
    return check


def _fl():
    from . import full_leaf_overlay
    return full_leaf_overlay


def _shape_record(lx, lz, m, shell, board) -> Dict[str, int]:
    """One leaf shape in the site's leaf-record grammar (a record of scalars; a nested list of lists is not one)."""
    return {"lx": int(lx), "lz": int(lz), "leaves": int(m), "shellT": int(shell), "boardT": int(board)}


def _key(site: Dict[str, Any]) -> str:
    """A site's key in the published block (the site's leaf-record keys are letters, digits and underscores)."""
    return site["site"].replace(":", "_")


def _shape_row(site: str, shapes: Counter, calls: int, controlled: bool) -> Dict[str, Any]:
    """One site's record: its shapes (lx, lz, leaves per call), the calls, the T the shell saves and the site's charge."""
    delta, rows = 0, []
    for (lx, lz), m in sorted(shapes.items()):
        shell, board = spl.leaf_costs(lx, lz, controlled)
        delta += (shell - board) * m * calls
        rows.append(_shape_record(lx, lz, m, shell, board))
    return {"site": site, "calls": int(calls), "controlled": controlled, "shapes": rows, "deltaT": int(delta),
            "leaves": int(calls * sum(m for m in shapes.values())), "charge": spl.phase_charge(shapes)}


# ============================================================================ the full order-finding board
def _check_run(full, view_full, *, design, hybrid, aqft) -> str:
    fl = _fl()
    need(epoch_of(epoch.model_of()) == EPOCH, f"{CLASS}-route", f"the {spl.LABEL} rule is qualified against engine model {EPOCH} only")
    key = fl._check(full)                        # delta = DESIGN_DELTA only, the exact reference price with its census
    need(aqft is None and "aqft" not in view_full, f"{CLASS}-aqft",
         f"a {spl.LABEL} beside an approximate-QFT driver is not priced")
    need("primitive" not in view_full, f"{CLASS}-twice", f"a {spl.LABEL} beside a full-board primitive")
    need("leaf" not in view_full, f"{CLASS}-twice", "a run has one leaf")
    from . import phase_overlay as po
    need("phaseSteps" not in view_full and not po.parse_phase(design), f"{CLASS}-design",
         f"a {spl.LABEL} beside a catalytic phase-product step is not priced: a catalytic step already takes the shell with its "
         "own gradient and error ceiling")
    return key


def _design_families(P, full, design, measured: bool):
    """({family: census}, {family: workspace}, peak_extra) of the run's QFT families under its design (None: every family native):
    the family census `full_leaf_overlay` reads (`price_design` with no phase steps) and the designed families' site workspace,
    as `full_leaf_overlay._cma_reference` takes them."""
    from . import qft_overlay, readout_overlay, readout_qft_overlay
    fl = _fl()
    if measured:
        rm = readout_overlay.project(P, full)
        base0, rot0, peak_extra, skip = int(rm["TBase"]), int(rm["rotations"]), int(rm["peakExtra"]), int(rm["rounds"])
    else:
        base0, rot0, peak_extra, skip = int(full["T_base"]), int(full["rotations"]), int(full["peak_extra"]), None
    if design is None:
        return fl._reference_family_rotations(full, {}, measured), {}, peak_extra
    plan = readout_qft_overlay.check_design_under_readout(design) if measured else qft_overlay.parse_design(design)
    try:
        j = qft_overlay.price_design(P, full, plan, base=base0, rotations=rot0, peak_extra=peak_extra, skip_width=skip,
                                     phase_plan=None)
    except qft_overlay.QftOverlayRefused as error:
        refuse(f"{CLASS}-design", str(error))
    designed = set(j["substituted"])
    workspace = {f: (None if e["construction"] == "banded" else int(e["workspaceQubits"]))
                 for f, e in j["families"].items() if f in designed}
    return fl._reference_family_rotations(full, j["families"], measured), workspace, peak_extra


def _reference_sites(P, full, *, measured: bool, design=None):
    """(site records, {phase: charge}, workspace, peak_extra) of the reference run: Steps 1/2/4/5 and the native QFT families
    (a designed family has its own construction and no leaf product)."""
    from . import phase_overlay as po, qft_overlay
    fl, fo = _fl(), None
    fams, workspace, peak_extra = _design_families(P, full, design, measured)
    from . import fallback_overlay as fo
    step_rot = fo._step_parts(full)
    sites, leafq = [], {}
    for s in STEPS:
        calls, shapes = fl._step_shapes(P, full, s)
        rec = _shape_row(s, shapes, calls, po.CONTROLLED[s])
        need(sum((lx + lz) * m for (lx, lz), m in shapes.items()) * calls == int(step_rot[s]), f"{CLASS}-census",
             f"{s}: its leaves hold {sum((lx + lz) * m for (lx, lz), m in shapes.items()) * calls} rotation sites, but the "
             f"part has {step_rot[s]}")
        sites.append(rec)
        leafq[po.STEP_PHASE[s]] = max(leafq.get(po.STEP_PHASE[s], 0), rec["charge"])
    for f, c in fams.items():
        if c["construction"] != "native":
            continue                      # a banded or merged family: its own construction, no leaf product
        shapes = fl._shapes_of(fl._twiddles_of(P, full, c["width"]))
        per_call = sum((lx + lz) * m for (lx, lz), m in shapes.items())
        need(per_call * c["count"] == c["rotations"], f"{CLASS}-census",
             f"QFT family {f!r}: its twiddle leaves hold {per_call * c['count']} rotation sites, but its part has {c['rotations']}")
        rec = _shape_row(f"qft:{f}", shapes, c["count"], False)
        sites.append(rec)
        leafq[f] = rec["charge"]
    return sites, leafq, workspace, peak_extra


def _reference_qubits(P, full, leafq, workspace, peak_extra, *, measured: bool) -> int:
    """The qubits the charged phases add: `qft_overlay.site_excess` on the run's live-qubit timeline (with the design's family
    workspaces) with the charges, less the same without them (the run's own design excess, already in its Q)."""
    from . import qft_overlay
    fa = engine.load().fullalg
    sites = qft_overlay._site_extras(fa, P, full, measured)
    with_leaf = qft_overlay.site_excess(sites, peak_extra, workspace, _need("qubits"), leaf=leafq)
    without = qft_overlay.site_excess(sites, peak_extra, workspace, _need("qubits"), leaf={})
    return int(with_leaf - without)


def _hybrid_sites(P, full, view_full, bound):
    """(site records, per-slot charge, iqft charge) of the HRS-PP-hybrid run: its leaf census rows and, coherent, the exponent IQFT."""
    from . import hybrid_census as hc
    fl = _fl()
    h = view_full.get("hybrid")
    need(h is not None, f"{CLASS}-route", "the hybrid's projection is not on the view")
    R = int(h["rounds"])
    member_slots = {m["slot"] for e in (h.get("families") or {}).values() for m in e["members"]}
    templates = ("qft", "scaled_qft", "approx_qft") + fl.HYBRID_PRODUCT_TEMPLATES
    sites, charges = [], {}
    for r in h["census"]:
        if r["template"] not in templates or r["slot"] in member_slots:
            continue
        _angle, what, controlled = fl.hybrid_row_leaves(P, full, r)
        shapes = fl._shapes_of(what)
        rec = _shape_row(f"hybrid:{r['slot']}", shapes, R * int(r["perRound"]), controlled)
        sites.append(rec)
        charges[r["slot"]] = rec["charge"]
    iqft = 0
    if bound.readout == "coherent":
        xW = int(full["widths"]["xW"])
        shapes = fl._shapes_of(fl._twiddles_of(P, full, xW))
        need(sum((lx + lz) * m for (lx, lz), m in shapes.items()) == int(h["iqftRotations"]), f"{CLASS}-census",
             "the coherent exponent IQFT's twiddle leaves are not its rotations")
        rec = _shape_row("hybrid:iqft", shapes, 1, False)
        sites.append(rec)
        iqft = rec["charge"]
    return sites, charges, iqft


def _hybrid_qubits(view_full, bound, charges, iqft) -> int:
    h = view_full["hybrid"]
    terms = dict(h["timeline"]["designedTerms"])
    candidates = [bound.peak_extra + int(h["workspaceQubits"]), *terms.values()]
    if bound.readout == "coherent":
        candidates.append(int(bound.exponent_qft_peak))
    old_peak = max(candidates)
    new_terms = dict(terms)
    for slot, charge in charges.items():
        need(slot in new_terms, f"{CLASS}-qubits", f"hybrid row {slot} has no timeline term")
        new_terms[slot] = int(new_terms[slot]) + charge
    new_candidates = [bound.peak_extra + int(h["workspaceQubits"]), *new_terms.values()]
    if bound.readout == "coherent":
        new_candidates.append(int(bound.exponent_qft_peak) + iqft)
    return max(new_candidates) - old_peak


def _ranked_base(view_full) -> Dict[str, Any]:
    from . import mapping
    return mapping.ranked_price_of({k: v for k, v in view_full.items() if k != "leaf"})


def price_full(P, full, view_full, leaf, *, design=None, measured: bool = False, hybrid=None, fallback=None,
               aqft=None) -> Dict[str, Any]:
    """The `fullRun["leaf"]` block of the signed-product leaf on the full board, on top of the run's own ranked price."""
    need(spl.is_form(leaf), f"{CLASS}-malformed", f"not a {spl.LABEL}")
    _check_run(full, view_full, design=design, hybrid=hybrid, aqft=aqft)
    base = dict(_ranked_base(view_full))
    if not any(k in view_full for k in ("readout", "hybrid", "readoutQft", "qft", "aqft", "primitive")):
        # The plain coherent reference run: its row's Q is the engine's live peak (`qubits_peak`, the panel's own Q), not the
        # layout total the ranked price carries (`mapping.reference_circuit_priced`).
        base["qubits"] = int(full["qubits_peak"])
    if hybrid is not None:
        route = f"hybrid-{hybrid.readout}"
        need(measured == (hybrid.readout == "measured"), f"{CLASS}-route", "a measured hybrid is priced beside the measured readout")
        sites, charges, iqft = _hybrid_sites(P, full, view_full, hybrid)
        extra = _hybrid_qubits(view_full, hybrid, charges, iqft)
    else:
        route = "reference-measured" if measured else "reference-coherent"
        sites, leafq, workspace, peak_extra = _reference_sites(P, full, measured=measured, design=design)
        extra = _reference_qubits(P, full, leafq, workspace, peak_extra, measured=measured)
    delta_t = sum(s["deltaT"] for s in sites)
    need(delta_t < 0, f"{CLASS}-census", "the shell saves no T on this run")
    ranked = base["T"] + delta_t
    need(ranked > 0, f"{CLASS}-census", f"the leaf's T {ranked!r} is not a positive count")
    kind = "expected" if "expected" in view_full else "deterministic"
    qubits = int(base["qubits"]) + int(extra)
    return {"schema": phase_leaf.PRICE_SCHEMA, "form": spl.FORM, "rule": RULE, "rankedT": ranked, "tKind": kind,
            "params": {"route": route, "baseT": float(base["T"]), "baseQubits": int(base["qubits"]),
                       "shellDeltaT": int(delta_t), "extraQubits": int(extra), "baseExpected": kind == "expected",
                       "qubitRule": QUBIT_RULE, "ruleSha256": f"sha256:{rule_fingerprint()}",
                       **{f"shapes_{_key(s)}": s["shapes"] for s in sites}},
            "ledger": {"rule": LEDGER_RULE},
            "sites": {_key(s): {k: v for k, v in s.items() if k not in ("site", "shapes")} for s in sites},
            "qubits": qubits}


# ============================================================================ the PhaseProduct board
def pp_extra_qubits(paths) -> int:
    """The qubits the shell leaf adds to a PhaseProduct's peak: per root-to-leaf path `max(tablePeak, parentExtra + leafHold
    [+ charge])`, the largest over the paths, charged less uncharged. ForShor's `Shor.ppExtra`
    (`Implementation/QubitCount/LeafPeak.lean`) states the same arithmetic and `LeafPeakGrid.lean` checks it on this
    function's rows (`pytests/data/signed_product_lean_grid.json`)."""
    old_peak = new_peak = 0
    for p in paths:
        w = p["leafProducts"] // 2
        charge = spl.shell_qubit_charge(w, w)
        old_peak = max(old_peak, p["tablePeak"], p["parentExtra"] + p["leafHold"])
        new_peak = max(new_peak, p["tablePeak"], p["parentExtra"] + p["leafHold"] + charge)
    return new_peak - old_peak


def price_pp(policy, view: Dict[str, Any], leaf, delta) -> Dict[str, Any]:
    """The `panel["leaf"]` block on the PhaseProduct board: the one product's leaves, on the standalone serial layout."""
    from . import pp_cma, pp_leaf_overlay
    need(spl.is_form(leaf), f"{CLASS}-malformed", f"not a {spl.LABEL}")
    pp_leaf_overlay._check_view(view, delta)
    key = delta if isinstance(delta, str) else next(k for k, v in DELTA_VALUES.items() if v == delta)
    from . import pp_provider
    inputs = pp_cma.pp_board_inputs(policy, key, view=None if isinstance(policy, pp_provider.PhaseProduct) else view)
    shapes, costs = inputs["shapes"], inputs["leafCosts"]
    delta_t, rows = 0, []
    for (lx, lz), m in sorted(shapes.items()):
        shell, board = costs[(lx, lz)]
        delta_t += m * (shell - board)
        rows.append(_shape_record(lx, lz, m, shell, board))
    need(delta_t < 0, f"{CLASS}-census", "the shell saves no T on this product")
    extra = pp_extra_qubits(inputs["paths"])
    base_q = int(view["qubits"])
    return {"schema": phase_leaf.PRICE_SCHEMA, "form": spl.FORM, "rule": RULE, "rankedT": float(view["T"]) + delta_t,
            "tKind": "deterministic",
            "params": {"baseT": float(view["T"]), "baseQubits": base_q, "shellDeltaT": int(delta_t),
                       "extraQubits": int(extra), "qubitRule": QUBIT_RULE, "shapes": rows,
                       "ruleSha256": f"sha256:{rule_fingerprint()}"},
            "ledger": {"rule": LEDGER_RULE},
            **({"qubits": base_q + int(extra)} if extra else {})}


def project_full(P, full, view_full, leaf, **kw) -> Dict[str, Any]:
    return json.loads(json.dumps(price_full(P, full, view_full, leaf, **kw)))
