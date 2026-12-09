"""The HRS-PP-hybrid comparator, composed with the choices `comparator_overlay` refuses: a fork of its check and price.

`comparator_overlay` is the byte-for-byte ORACLE and is never edited (its bytes are hashed into published panels' `ruleSha256`).
This module imports its pure helpers and re-spells `check_design`, `_apply_design`, `project`, `bind_compiled_hybrid` and
`price_run` with the rows below. Every entry point first asks the old module: a shape it accepts is priced by it, untouched
(its `ruleSha256`, its output, byte for byte); only a shape it refuses, and this module accepts, is priced here, and carries
THIS module's `ruleSha256`. A shape both refuse keeps the old refusal (message and class). `project_fork` is the forked
price on its own: on every shape the old module accepts it returns the old price to the last digit, the `ruleSha256` and
`componentRules` keys aside (the reduction oracle of `pytests/test_hybrid_compose.py`).

THE ROWS (what each frees, and the one thing it does not)
-----------------------------------------------------------------------------------------------------
B1  RULE-116 "the slot cut wins". A catalytic/exact family choice on a family the hybrid's approximate CT already cuts is
    priced: the cut slots keep their cut (cost, workspace and error charge `b_CT` / `b_cmp` unchanged, both from the same
    census rows), the family governs only the members that are NOT cut. An approximate (banded) family on a cut family
    stays refused (`R:cmp-approx-stacked`): two constructions of one transform.
    The T of the cut and its error charge stay one consistent pair because `_apply_design` never touches a cut row: the
    delta it adds is `(family cost - row cost)` over the UNCUT rows only, while `ct_allowance` / `cmp_allowance` read every
    cut row of the census, exactly as without the family.
B2  RULE-125. A scaled route (B-Y, B-ext, B-pp) beside no catalytic comparator family (the family absent or the explicit
    Ross-Selinger/exact): the a = -M member alone is built by the route on a catalyst of b = n qubits; the four a = 1
    members stay native. The catalyst and its preparation are decoupled from the family value: they follow from the
    route's own member (`scaledMemberOnly`). The entry is recorded under the `comparator` family with `scaledMemberOnly`
    true and the one `cmpLowM` member; a synthesis method on that family is refused as on a catalytic comparator
    (`R:fallback-catalytic`). Dominated on Q x T (probe_B2): it adds comparison rows only.
B3-A RULE-117, route A. An approximate comparator-family choice with the catalytic backend is priced beside the default
    route A (Lean `comparatorFamilyExactOn`): the a = 1 members are banded merged QFTs, the a = -M member is route A
    (multiplier then merged exact QFT, exact on b = n, ledger term 0). The family's allowance is spread over members of
    several widths (d + 2, d + 1, d + 1, w - v): each width takes `band_depth(width, family calls, allowance)`, and the
    family's error is the SUM over widths of `band_error(width, calls at that width, depth)`, at most the allowance
    (per-call error <= allowance / calls). B routes beside an approximate family, and a Ross-Selinger approximate
    comparator choice, stay refused (`R:cmp-approx-inside`).
G1 (hybrid half). Beside the COHERENT hybrid any family (data, work, comparator, exponent) is offered, as beside the
    measured readout; `scratch` and `exponent` beside the measured readout stay refused. Priced by the same census patch
    (the exponent IQFT is the one extra site, as `comparator_overlay` already prices it alone).

`split_rotations` and `price_hybrid` (A2/H5, RULE-114/137) are further down: a Step 4 synthesis method beside the hybrid is a
method on the hybrid's own P4 sites (`fallback_overlay.HYBRID_STEP_SLOTS["step4"]`); a catalytic Step 4 stays refused.

FAIL CLOSED. Every refusal is a `comparator_overlay.ComparatorRefused` whose message starts with its class.
"""
from __future__ import annotations

import copy
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Optional, Tuple

from . import comparator_overlay as co, engine, epoch, hybrid_census as hc, pp_provider, qft_overlay, readout_overlay
from .canon import epoch_of, sha256_hex
from .comparator_overlay import ComparatorRefused, need, refuse
from .full_leaf_overlay import (EXACT, HYBRID_PRODUCT_TEMPLATES, _all_wide, _cma_finish, _hybrid_leaf_scopes, _methods_on,
                                _occurrences, _rotations_block, _shapes_of, _split_fallback, _twiddles_of, group_allowances,
                                group_plan, hybrid_row_leaves)
from .mapping import DESIGN_DELTA

RULE = co.RULE
MODES = co.MODES
EPOCH = co.EPOCH
SCALED_ROUTES = co.SCALED_ROUTES
VERIFIER_PIN = co.VERIFIER_PIN
RS_EXACT = ("ross_selinger", "exact")


def rule_fingerprint() -> str:
    return sha256(Path(__file__).read_bytes()).hexdigest()


def component_rules() -> Dict[str, str]:
    """The old module's components, plus the old module itself: it is imported, so its bytes are part of this price."""
    return {**co.component_rules(), "comparator": co.rule_fingerprint()}


# ============================================================================ the design (fork of check_design)
def check_design(design, readout: str, bound: hc.Bound, scaled_route: Optional[str] = None) -> Dict[str, Any]:
    """`comparator_overlay.check_design` with the rows of the module docstring. Returns the same dict plus
    `scaledMemberOnly` (B2) and `cutMembers` ({family: [slots the family does not govern]}, B1)."""
    design = {} if design is None else design
    need(hasattr(design, "keys") and hasattr(design, "__getitem__"), "R:qft-design",
         f"a QFT design must be a mapping of families; got {type(design).__name__}")
    from .phase_overlay import STEPS as PHASE_STEPS, is_catalytic_step
    steps = sorted(k for k, v in design.items() if k in PHASE_STEPS and is_catalytic_step(v))
    need(not steps, "R:cmp-catalytic-step",
         f"the phase-product step(s) {steps}: a catalytic step is priced on the reference multiplier's Step 1/2/4/5 "
         "products, and the hybrid builds its own (Lean's `Shor.OptIn.comparatorCatalyticStep`)")
    if "scratch" in design:
        refuse("R:cmp-scratch-family", f"QFT family 'scratch' ({design['scratch']!r}): the hybrid has no scratch "
                                       f"register, so every value is refused, ross_selinger/exact included")
    if "exponent" in design and readout == "measured":
        try:
            from . import readout_qft_overlay
            readout_qft_overlay.check_design_under_readout({"exponent": design["exponent"]})
        except qft_overlay.QftOverlayRefused as error:
            refuse("R:exponent-measured", str(error))
    # freeing:G1h begin -- beside the coherent hybrid the other families are offered WITH the exponent family set (the design
    # body ForShor prints there, `FullRunDesign.coherentWideBody?`, needs it); without it the old refusal stands
    named = {k: v for k, v in design.items() if v is not None and k != "exponent"}
    if named and readout != "measured":
        need(design.get("exponent") is not None, "R:semiclassical",
             "a full-run design is offered beside the semiclassical readout; beside the coherent readout the other QFT "
             "families are offered with the exponent QFT family set")
    # freeing:G1h end
    rest = {k: v for k, v in design.items() if k != "comparator"}
    try:
        plan = qft_overlay.parse_design(rest)
    except qft_overlay.QftOverlayRefused as error:
        refuse("R:qft-design", str(error))
    cmp = co._value("comparator", design["comparator"]) if design.get("comparator") is not None else None
    for f, (_b, target, max_error) in list(plan.items()) + ([("comparator", cmp)] if cmp else []):
        if target == "approximate":
            try:
                qft_overlay.allowance_of(f, max_error)
            except qft_overlay.QftOverlayRefused as error:
                refuse("R:qft-design", str(error))
    route = hc.DEFAULT_SCALED_ROUTE if scaled_route is None else scaled_route
    live = {f: v for f, v in plan.items() if v[:2] != RS_EXACT}
    if cmp is not None and cmp[:2] != RS_EXACT:
        # freeing:B3A begin -- an approximate catalytic comparator family beside route A (Lean `comparatorFamilyExactOn`)
        need(cmp[1] == "exact" or (route == hc.DEFAULT_SCALED_ROUTE and cmp[0] == "catalytic"), "R:cmp-approx-inside",
             f"QFT family 'comparator' ({design['comparator']!r}): an approximate QftChoice on the comparator family is "
             f"priced beside route A with the catalytic backend only (the a = 1 members are banded, the a = -M member is "
             f"route A and exact); beside route {route} or with another backend it would approximate the a = -M member")
        # freeing:B3A end
        need(cmp[0] == "catalytic", "R:qft-design", f"QFT family 'comparator': {cmp!r}")
        live["comparator"] = cmp
    cut_members: Dict[str, list] = {}
    for f in ("data", "work", "comparator"):
        if f in live:
            cut = sorted(r["slot"] for r in hc.family_rows(bound.rows, f) if co.row_cut(r))
            if cut:
                # freeing:B1 begin -- the slot cut wins: an exact family governs the members that are not cut
                need(live[f][1] == "exact", "R:cmp-approx-stacked",
                     f"QFT family {f!r} ({design[f]!r}) is approximate on a family the hybrid's approximate CT already "
                     f"cuts (Lean's approxCTNotStacked): an exact family choice governs the members that are not cut, "
                     f"an approximate one is two constructions of the same transform")
                cut_members[f] = cut
                # freeing:B1 end
    need(route in SCALED_ROUTES, "R:cmp-scaled-route",
         f"route {route!r} for the a = -M member is not one of {list(SCALED_ROUTES)}")
    # freeing:B2 begin -- a scaled route beside no catalytic comparator family: the a = -M member alone is built by it
    scaled_member_only = "comparator" not in live and route != hc.DEFAULT_SCALED_ROUTE
    # freeing:B2 end
    if live:
        try:
            qft_overlay.check_budget({f: v for f, v in live.items()})
        except qft_overlay.QftOverlayRefused as error:
            refuse("R:budget", str(error))
    out = {"verdict": "A" if live or scaled_member_only else "A0", "plan": live, "nativeMembers": [], "scaledRoute": route}
    if scaled_member_only:
        out["scaledMemberOnly"] = True
    if cut_members:
        out["cutMembers"] = cut_members
    return out


# ============================================================================ the compiled forms the intake narrows on
def scaled_member_alone(family) -> bool:
    """B2, on the intake's compiled comparator family (`{backend, target, ...}` or None): a scaled route beside no
    catalytic family prices the a = -M member alone iff the family is absent or exact."""
    return family is None or family.get("target") == "exact"


def approx_family_on_route_a(route: str, family) -> bool:
    """B3-A, on the intake's compiled comparator family: approximate, catalytic, beside route A."""
    return route == hc.DEFAULT_SCALED_ROUTE and family.get("backend") == "catalytic"


def step4_is_method(value) -> bool:
    """A compiled `phase_product.step4` that is a synthesis method (`{"backend": m}`), not a construction."""
    fo = _fo()
    return isinstance(value, dict) and set(value) == {"backend"} and value["backend"] in fo.METHODS


COHERENT_WIDE_FAMILIES = ("data", "work", "comparator", "exponent")


def coherent_wide_families(printed, qft_choice_of, refused):
    """G1, the coherent hybrid's design body ForShor prints for the exponent family beside other families
    (`FullRunDesign.coherentWideBody?`): `{family: choice}` of `submitted_full_run`'s `qft` object, or None when the body
    is the exponent-only one (the existing gate rules on that). `qft_choice_of(family, choice)` is the intake's reader,
    `refused(message)` builds its refusal. A body that is neither shape is refused by name."""
    selection = printed.get("submitted_full_run")
    body = selection.get("design") if isinstance(selection, dict) else None
    qft = body.get("qft") if isinstance(body, dict) else None
    if not isinstance(qft, dict) or set(qft) <= {"exponent"}:
        return None
    ok = (set(selection) == {"schema", "design"} and selection.get("schema") == "forshor.full-run-selection/v1"
          and set(body) == {"schema", "qft"} and body.get("schema") == "forshor.design-local/v1"
          and set(qft) <= set(COHERENT_WIDE_FAMILIES) and "exponent" in qft)
    if not ok:
        raise refused("compiled submitted_full_run is not accepted beside the coherent HRS-PP-hybrid: a design with other "
                      "QFT families needs the exponent family set (data, work and comparator are the hybrid's own "
                      f"families), and the export carries {selection!r}")
    return {family: qft_choice_of(family, choice) for family, choice in qft.items()}


def old_accepts(design, readout: str, bound: hc.Bound, scaled_route: Optional[str] = None) -> bool:
    """Whether `comparator_overlay.check_design` accepts (the dispatch rule: the fork is entered only when it does not)."""
    try:
        co.check_design(design, readout, bound, scaled_route)
    except ComparatorRefused:
        return False
    return True


# ============================================================================ the price (fork of _apply_design)
def _scaled_member(admitted, by_slot, R, workspace, entry, b_needed, d_base, d_rot):
    """The a = -M member under route `admitted['scaledRoute']`: exact on the shared b = n gradient, ledger term 0."""
    route = admitted["scaledRoute"]
    for r in by_slot.get("cmpLowM", []):
        n, count = int(r["xw"]), R * r["perRound"]
        c = co.scaled_route_cost(n, route)
        d_base += (4 * c["ands"] - r["TBase"]) * count
        d_rot -= r["rotations"] * count
        b_needed = max(b_needed, c["b"])
        workspace["cmpLowM"] = c["workspace"]
        entry["members"].append({"slot": "cmpLowM", "width": n, "count": count, "a": "-M", "route": route,
                                 "ands": c["ands"], "TBaseCall": 4 * c["ands"], "workspaceQubits": c["workspace"],
                                 "b": c["b"], "exactTBase": r["TBase"], "exactRotations": r["rotations"],
                                 "realization": c["realization"], "errorBound": 0.0})
    return b_needed, d_base, d_rot


def _apply_design(lp, bound, costs, admitted, negate, iqft=None) -> Dict[str, Any]:
    """`comparator_overlay._apply_design`, with: cut rows left untouched (B1), a family's error summed over its widths
    (B3-A), and the scaled-member-only entry (B2). On a design none of these touch it is the old function's arithmetic."""
    fa = co._fa()
    R = bound.rounds
    by_slot = {}
    for r in costs["rows"]:
        by_slot.setdefault(r["slot"], []).append(r)
    d_base = d_rot = 0
    families, bounds, workspace, b_needed, claimed = {}, {}, {}, 0, Fraction(0)
    for family, (backend, target, max_error) in sorted(admitted["plan"].items()):
        if family == "exponent":
            need(iqft is not None and bound.readout == "coherent", "R:exponent-measured",
                 "the exponent QFT family names the coherent run's exponent IQFT, which the measured readout removes")
            rows = [{"slot": "exponent", "xw": bound.xW, "perRound": 1, "TBase": int(iqft[0]), "rotations": int(iqft[1])}]
        else:
            rows = [r for r in costs["rows"] if r["slot"] in hc.QFT_FAMILY_SLOTS[family]]
        # freeing:B1 begin -- the cut rows are the hybrid's own transforms: the family governs the rest
        cut_slots = set((admitted.get("cutMembers") or {}).get(family, ()))
        rows = [r for r in rows if r["slot"] not in cut_slots]
        # freeing:B1 end
        per = 1 if family == "exponent" else R
        calls = per * sum(r["perRound"] for r in rows)
        allowance = qft_overlay.allowance_of(family, max_error) if target == "approximate" else Fraction(0)
        entry = {"backend": backend, "target": target, "maxError": max_error, "allowance": str(allowance),
                 "calls": calls, "members": [], "nativeMembers": []}
        if cut_slots:
            entry["cutMembers"] = sorted(cut_slots)
        error_by_width: Dict[int, Fraction] = {}
        calls_by_width: Dict[int, int] = {}
        for r in rows:
            w = int(r["xw"])
            calls_by_width[w] = calls_by_width.get(w, 0) + per * r["perRound"]
        for r in rows:
            w, count = int(r["xw"]), per * r["perRound"]
            depth = qft_overlay.band_depth(w, calls, allowance)
            k = depth - 1
            need(k >= 1, "R:qft-design", f"QFT family {family!r}: max_error {max_error!r} admits a band of depth {depth}")
            member = {"slot": r["slot"], "width": w, "count": count, "kMax": k,
                      "exactTBase": r["TBase"], "exactRotations": r["rotations"]}
            if backend == "ross_selinger":
                bb, br = qft_overlay.band_census(w, k)
                from l2q_full.bloqs.qft import ReferenceQFT
                eb = fa.cc.split(ReferenceQFT(w, k_max=k))
                need(int(eb.base) == bb and int(eb.rot) <= br, "R:qft-design",
                     f"ReferenceQFT({w}, k_max={k}) splits as ({eb.base}, {eb.rot}), not covered by ({bb}, {br})")
                d_base += (bb - r["TBase"]) * count
                d_rot += (br - r["rotations"]) * count
                workspace[r["slot"]] = None
                member.update(construction="banded", bandedTBase=bb, bandedRotations=br)
            else:
                p = qft_overlay.merged_plan(w, k)
                d_base += (4 * p["ands"] - r["TBase"]) * count
                d_rot -= r["rotations"] * count
                b_needed = max(b_needed, k + 1)
                workspace[r["slot"]] = p["workspace"]
                member.update(construction="bandedMerged" if k < w - 1 else "merged", mergedAnds=p["ands"],
                              mergedTBase=4 * p["ands"], workspaceQubits=p["workspace"])
            # one width: the family's `calls` are all at it, so this is the old `band_error(w, calls, depth)`; several
            # widths (B3-A): the sum over widths of band_error(width, calls at width, depth), <= allowance
            error_by_width[w] = qft_overlay.band_error(w, calls_by_width[w], depth)
            entry["members"].append(member)
        error = sum(error_by_width.values(), Fraction(0))
        if family == "comparator":
            b_needed, d_base, d_rot = _scaled_member(admitted, by_slot, R, workspace, entry, b_needed, d_base, d_rot)
        need(error <= allowance, "R:qft-design", f"family {family!r}: bound {float(error)!r} exceeds {max_error!r}")
        entry["errorBound"] = qft_overlay._upper_float(error)
        bounds[family] = error
        claimed += allowance
        families[family] = entry
    # freeing:B2 begin -- the scaled member alone: its catalyst follows from the route, not from a family value
    if admitted.get("scaledMemberOnly"):
        entry = {"backend": "ross_selinger", "target": "exact", "maxError": None, "allowance": "0", "calls": 0,
                 "members": [], "nativeMembers": [], "scaledMemberOnly": True}
        b_needed, d_base, d_rot = _scaled_member(admitted, by_slot, R, workspace, entry, b_needed, d_base, d_rot)
        entry["errorBound"] = 0.0
        bounds["comparator"] = Fraction(0)
        families["comparator"] = entry
    # freeing:B2 end
    return {"dBase": d_base, "dRot": d_rot, "families": families, "bounds": bounds, "workspace": workspace,
            "b": b_needed, "claimed": claimed}


# ============================================================================ the projection (fork of project)
def project_fork(policy, coherent, bound: hc.Bound, *, design=None, scaled_route=None, selective_kick=None) -> Dict[str, Any]:
    """`comparator_overlay.project` on the forked check and design patch; the code is the old function's, line for line,
    with `designed` also true for a scaled-member-only route. Always the fork; `project` below is the dispatcher."""
    fa = co._fa()
    co._check_coherent(fa, coherent)
    if selective_kick is not None:
        refuse("R:cmp-selective-kick", "selectiveKick is not priced yet: it is sequenced after the phase-step catalysis "
                                       "(CMA) plumbing; its rows are enumerated (selective_kick_inventory) but not "
                                       "priced")
    lp = co._lp(policy)
    negate = coherent["negate"]
    widths = coherent["widths"]
    need((widths["yW"], widths["workW"], widths["xW"]) == (bound.d, bound.w, bound.xW) and bound.rounds == bound.xW,
         "R:hybrid-convention", "the bound census is not at the reference run's widths")
    delta_key, delta = co._delta(coherent["delta"])
    if bound.selected:
        need(design is None and scaled_route is None, "R:hybrid-selection",
             "a census bound from a compiled export carries its own design and route; they are not overridden")
        design, scaled_route = bound.design, bound.scaled_route
    admitted = check_design(design, bound.readout, bound, scaled_route)
    designed = bool(admitted["plan"]) or bool(admitted.get("scaledMemberOnly"))
    if designed:
        need(delta_key == DESIGN_DELTA, "R:design-delta",
             f"a full-run design is qualified at delta {DESIGN_DELTA} only, not {delta_key}")
    checked = co.check_reference_parts(lp, coherent)
    R = bound.rounds
    costs = co.core_cost(lp, bound, negate)
    iq = pp_provider.of(lp).qft_cost(R, fa.HEADLINE.with_(negate=negate))
    measured = None
    if bound.readout == "measured":
        measured = readout_overlay.project(policy, coherent) if not isinstance(policy, fa.lpol.PhasePolicy) else None
        if measured is not None:
            ff = int(measured["rotations"]) - (int(coherent["rotations"]) - int(measured["iqftRotations"]))
            need(int(measured["rounds"]) == R and ff == R - 1 and int(measured["iqftTBase"]) == int(iq.base),
                 "R:reference", "the readout's census patch is not the reference's")
        base, rotations = R * costs["TBase"], R * costs["rotations"] + (R - 1)
    else:
        iqfts = [p for p in coherent["parts"] if p["site"] == "qft" and p["xw"] == R and p["count"] == 1]
        need(len(iqfts) == 1 and iqfts[0]["rotations"] == iq.rot, "R:reference", "the coherent reference needs one "
                                                                                 "exponent IQFT")
        base, rotations = int(iq.base) + R * costs["TBase"], int(iq.rot) + R * costs["rotations"]

    patch = _apply_design(lp, bound, costs, admitted, negate,
                          iqft=None if bound.readout == "measured" else (int(iq.base), int(iq.rot)))
    base += patch["dBase"]
    rotations += patch["dRot"]
    need(base >= 0 and rotations >= 1, "R:hybrid-census", f"invalid census ({base}, {rotations})")

    b_ct = R * co.ct_allowance(bound.rows)
    b_cmp = R * co.cmp_allowance(bound.rows)
    floor = R * co.ct_floor(bound.rows)
    need(b_ct + b_cmp >= floor, "R:ledger", "the CT charges fall below their formula-free floor (S6)")
    L = co.ledger(coherent["delta"], rotations, families=patch["claimed"], bounds=patch["bounds"], b_ct=b_ct, b_cmp=b_cmp,
                  catalytic=bool(patch["b"]), designed=designed)
    identity, rate, eps, prep, rest = L["identity"], L["rate"], L["eps"], L["prep"], L["rest"]
    reserved, pool, ledger_total = L["reserved"], L["pool"], L["total"]
    catalyst, prep_t = None, 0.0
    if patch["b"]:
        cs, _ = qft_overlay._catalysis()
        b = patch["b"]
        need(b >= qft_overlay.B_MIN and 0 < prep / (b - 3) < 1, "R:catalyst", f"a catalyst of {b} qubits")
        prep_t = float(cs.catalyst_prep_T(b, float(prep)))
        catalyst = {"backend": "catalytic", "families": sorted(patch["families"]), "b": b, "registerQubits": b,
                    "prepBudget": str(prep), "prepRotations": b - 3, "prepT": prep_t, "T": prep_t,
                    "bRule": "b = max over the catalytic members of k_max + 1; the a = -M member contributes n = w - v"}
    T = base + rotations * rate + prep_t

    terms = dict(bound.terms)
    peak_extra = bound.peak_extra
    excess = 0
    sites = dict(terms)
    if bound.readout == "coherent":
        sites["exponent"] = int(bound.exponent_qft_peak)
    if patch["workspace"]:
        excess = qft_overlay.site_excess(sites, max(sites.values()), patch["workspace"],
                                         lambda c, m: need(c, "R:qubits", m))
    b_q = catalyst["b"] if catalyst else 0
    qubits = bound.base + peak_extra + excess + b_q
    new_terms = dict(terms)
    designed_exponent = None
    for slot, ws in patch["workspace"].items():
        if slot == "exponent":
            designed_exponent = max(sites[slot], 1) if ws is None else ws
            continue
        new_terms[slot] = max(terms[slot], 1) if ws is None else ws
    layout = {"registers": dict(bound.static["registers"]), "total": bound.static["total"] + b_q + excess,
              "staticTotal": bound.static["total"], "rule": bound.static["rule"]}
    if b_q:
        layout["registers"]["catalyst"] = b_q
    out = {
        "mode": MODES[bound.readout], "pricingRule": RULE, "ruleSha256": rule_fingerprint(),
        "componentRules": component_rules(), "epoch": EPOCH, "delta": delta_key,
        "T": T, "TBase": int(base), "rotations": int(rotations), "tPerRotation": rate, "eps": eps,
        "core": {"TBase": costs["TBase"], "rotations": costs["rotations"], "toffoliT": costs["toffoliT"],
                 "gradientT": costs["gradientT"], "gradientRotations": costs["gradientRotations"]},
        "census": costs["rows"], "ops": bound.ops, "provider": bound.provider, "approxCT": bound.cutoffs.to_json(),
        "timeline": {"base": bound.base, "terms": terms, "designedTerms": new_terms, "peakExtra": peak_extra,
                     "exponentQftPeak": bound.exponent_qft_peak,
                     **({"designedExponentQftPeak": designed_exponent} if designed_exponent is not None else {})},
        "qubits": qubits, "workspaceQubits": excess, "catalystQubits": b_q, "layout": layout,
        "families": patch["families"], "nativeMembers": admitted["nativeMembers"], "verdict": admitted["verdict"],
        "scaledRoute": admitted["scaledRoute"], "design": design,
        "catalyst": catalyst, "identity": identity, "referencePartsChecked": checked,
        "budget": {"delta": delta_key, "reserved": str(reserved), "pool": str(pool), "allowances": str(patch["claimed"]),
                   "prepBudget": str(prep), "synthesisBudget": str(rest),
                   "ledger": {"hybridCT": str(b_ct), "hybridCTFloor": str(floor), "comparator": str(b_cmp),
                              "qftFamilies": {f: str(v) for f, v in patch["bounds"].items()},
                              "gradientPrepare": str(prep), "synthesis": str(rotations * Fraction(eps)),
                              "total": str(ledger_total)}},
        "censusTrust": co.CENSUS_TRUST, "evidence": bound.evidence,
    }
    if bound.step3 != hc.DEFAULT_STEP3:
        out["step3"] = bound.step3
    if bound.readout == "measured":
        out.update(rounds=R, iqftTBase=int(iq.base), iqftRotations=int(iq.rot), feedForwardRotations=R - 1,
                   readoutTBase=measured["TBase"] if measured else None)
    else:
        out.update(rounds=R, iqftTBase=int(iq.base), iqftRotations=int(iq.rot))
    return out


def project(policy, coherent, bound: hc.Bound, *, design=None, scaled_route=None, selective_kick=None) -> Dict[str, Any]:
    """The dispatcher: the old module prices every shape it accepts (its own `ruleSha256`, byte for byte); the fork prices
    a shape the old module refuses and this module accepts; a shape both refuse keeps the old refusal."""
    d, r = (bound.design, bound.scaled_route) if bound.selected else (design, scaled_route)
    if bound.selected and not (design is None and scaled_route is None):
        return co.project(policy, coherent, bound, design=design, scaled_route=scaled_route,
                          selective_kick=selective_kick)       # the old module's own R:hybrid-selection refusal
    if old_accepts(d, bound.readout, bound, r):
        return co.project(policy, coherent, bound, design=design, scaled_route=scaled_route,
                          selective_kick=selective_kick)
    try:
        return project_fork(policy, coherent, bound, design=design, scaled_route=scaled_route,
                            selective_kick=selective_kick)
    except ComparatorRefused:
        return co.project(policy, coherent, bound, design=design, scaled_route=scaled_route,
                          selective_kick=selective_kick)       # still refused: the old class and message


# ============================================================================ the binding (fork of bind_compiled_hybrid)
def _masked_selection(selection, route):
    """The selection the census binder compares with the masked document (route A there) -- after the intake's own route is
    compared with the route the document prints, which the masked comparison no longer sees."""
    if selection is None:
        return None
    need(selection.get("scaled_route") == route, "R:hybrid-selection",
         "the intake's comparator selection is not the one this document prints: scaled_route")
    return {**selection, "scaled_route": hc.DEFAULT_SCALED_ROUTE}


def _bind_masked(policy, document, *, verifier_pin, lean_source, selection):
    """`hybrid_census.bind_compiled_hybrid` for a document whose a = -M route is not A and whose design has no catalytic
    comparator family (B2): the census binder (frozen) refuses that pair, so it binds the same document with the route key
    set aside, and the route is restored on the bound census. Both hashes the binder takes of the document are those of
    the document as submitted. The route key's own form is checked here (`hybrid_census.route_of`)."""
    route = hc.route_of(document)
    masked = {k: v for k, v in document.items() if k != hc.SCALED_ROUTE_KEY}
    sel = _masked_selection(selection, route)
    bound = hc.bind_compiled_hybrid(policy, masked, verifier_pin=verifier_pin, lean_source=lean_source, selection=sel)
    return _unmask(bound, document, route)


def _unmask(bound: hc.Bound, document, route: str) -> hc.Bound:
    bound.scaled_route = route
    ev = bound.evidence
    ev["selection"] = {**ev["selection"], "scaled_route": route}
    ev["documentSha256"] = sha256_hex(document)
    if isinstance(ev.get("readout"), dict) and "irSha256" in ev["readout"]:
        ev["readout"] = {**ev["readout"], "irSha256": sha256_hex(document)}
    return bound


def _needs_mask(document) -> bool:
    """The route is not A and the design has no catalytic comparator family: the pair `hybrid_census` refuses by name."""
    try:
        route = hc.route_of(document)
        cmp_choice = (hc.design_of(document) or {}).get("comparator")
    except ValueError:
        return False
    return route != hc.DEFAULT_SCALED_ROUTE and not (isinstance(cmp_choice, dict) and cmp_choice.get("backend") == "catalytic")


def bind_compiled_hybrid(policy, document, *, verifier_pin, lean_source, selection=None) -> hc.Bound:
    """The intake's entry. The old binder first; if it refuses, the forked binder (this module's design check, and the
    census binder with the B2 pair set aside); if that refuses too, the OLD refusal."""
    try:
        return co.bind_compiled_hybrid(policy, document, verifier_pin=verifier_pin, lean_source=lean_source,
                                       selection=selection)
    except ValueError as old:
        try:
            if _needs_mask(document):
                bound = _bind_masked(policy, document, verifier_pin=verifier_pin, lean_source=lean_source,
                                     selection=selection)
            else:
                bound = hc.bind_compiled_hybrid(policy, document, verifier_pin=verifier_pin, lean_source=lean_source,
                                                selection=selection)
            admitted = check_design(bound.design, bound.readout, bound, bound.scaled_route)
        except ValueError:
            raise old
        bound.evidence["verdict"] = admitted["verdict"]
        return bound


def bind_provider_hybrid(provider, document, *, lean_source: bytes, selection=None) -> hc.Bound:
    """`request.bind_provider_hybrid` (a tree's document) on the forked design check, after the old one."""
    from . import request
    try:
        return request.bind_provider_hybrid(provider, document, lean_source=lean_source, selection=selection)
    except ValueError as old:
        try:
            if _needs_mask(document):
                route = hc.route_of(document)
                masked = {k: v for k, v in document.items() if k != hc.SCALED_ROUTE_KEY}
                sel = _masked_selection(selection, route)
                bound = _unmask(hc.bind_compiled_hybrid(provider.policy, masked, verifier_pin=VERIFIER_PIN,
                                                        lean_source=lean_source, selection=sel, provider=provider),
                                document, route)
            else:
                bound = hc.bind_compiled_hybrid(provider.policy, document, verifier_pin=VERIFIER_PIN,
                                                lean_source=lean_source, selection=selection, provider=provider)
            admitted = check_design(bound.design, bound.readout, bound, bound.scaled_route)
        except ValueError:
            raise old
        bound.evidence["verdict"] = admitted["verdict"]
        return bound


def price_run(policy, coherent, document, *, verifier_pin=None, lean_source=None, selection=None, selective_kick=None):
    """`comparator_overlay.price_run` through the dispatcher: without a hybrid selection the overlay is not entered."""
    if not co.applies(document):
        return co.price_run(policy, coherent, document, verifier_pin=verifier_pin, lean_source=lean_source,
                            selection=selection, selective_kick=selective_kick)
    bound = bind_compiled_hybrid(policy, document, verifier_pin=verifier_pin, lean_source=lean_source, selection=selection)
    return project(policy, coherent, bound, selective_kick=selective_kick)


# ============================================================================ A2 / H5: a Step 4 method beside the hybrid
# The hybrid's Step 4 is its own P4 products (`site4Low`, `site4High`: `fallback_overlay.HYBRID_STEP_SLOTS["step4"]`), so a
# method on `step4` names those sites, priced as a method on Steps 1, 2 and 5 is. The frozen `fallback_overlay.split_rotations`
# refuses it by name (`R:cmp-step4-method`); the wrapper below sets the `step4` method aside, hands the rest to the frozen
# split (every other refusal unchanged) and puts the method back. A CATALYTIC step4 beside the hybrid is not a method: the
# frozen split leaves it in the selection and the gate/binders keep refusing it.
def _fo():
    from . import fallback_overlay
    return fallback_overlay


def _step4_method(selection) -> Optional[str]:
    """The method a compiled selection puts on `step4` (never the default Ross-Selinger), or None."""
    fo = _fo()
    body = selection.get("design") if isinstance(selection, dict) else None
    steps = body.get("phase_product") if isinstance(body, dict) else None
    value = steps.get("step4") if isinstance(steps, dict) else None
    if isinstance(value, dict) and value.get("backend") in fo.METHODS and value["backend"] != fo.DEFAULT:
        return value["backend"]
    return None


def split_rotations(selection, *, hybrid: bool = False):
    """`fallback_overlay.split_rotations`, except that beside the hybrid a method on `step4` is kept (A2). Every selection
    the frozen split accepts is returned by it unchanged."""
    fo = _fo()
    method = _step4_method(selection) if hybrid else None
    if method is None:
        return fo.split_rotations(selection, hybrid=hybrid)
    fo.need(set(selection["design"]["phase_product"]["step4"]) == {"backend"}, "R:synthesis-malformed",
            f"phase-product 'step4': a synthesis method is a step's `backend` alone "
            f"({sorted(selection['design']['phase_product']['step4'])})")
    without = copy.deepcopy(dict(selection))
    steps = without["design"]["phase_product"]
    del steps["step4"]
    if not steps:
        del without["design"]["phase_product"]
    stripped, rotations = fo.split_rotations(without, hybrid=True)
    return stripped, dict(sorted({**rotations, "step4": method}.items()))


def strip_document(document, *, hybrid: bool):
    """`fallback_overlay.strip_document` on `split_rotations` above."""
    fo = _fo()
    if not hybrid:
        return fo.strip_document(document, hybrid=False)
    selection = document.get("submitted_full_run")
    stripped, rotations = split_rotations(selection, hybrid=True)
    if stripped is selection:
        return document, {}
    out = dict(document)
    body = stripped["design"]
    if body.get("qft") or any(k not in ("schema", "qft", "modmul") for k in body):
        out["submitted_full_run"] = stripped
    else:
        del out["submitted_full_run"]
    return out, rotations


def price_hybrid(policy, coherent, document, *, verifier_pin, lean_source) -> Dict[str, Any]:
    """`fallback_overlay.price_hybrid` on the forked split and the dispatching base price."""
    fo = _fo()
    doc, rotations = strip_document(document, hybrid=True)
    need(rotations, "R:fallback-family", "the selection names no synthesis method")
    bound = bind_compiled_hybrid(policy, doc, verifier_pin=verifier_pin, lean_source=lean_source)
    base = project(policy, coherent, bound)
    route = fo.HYBRID_ROUTES[base["mode"]]
    return fo.project(base, fo.sites_of(coherent, base, rotations, route=route), route=route)


def leaf_scopes(selection, *, hybrid: bool = False) -> Dict[str, str]:
    """`full_leaf_overlay.leaf_scopes` on the forked split (the explicit Ross-Selinger fields kept as it keeps them)."""
    fo = _fo()
    _stripped, rotations = split_rotations(selection, hybrid=hybrid)
    out = dict(rotations)
    body = selection.get("design") if isinstance(selection, dict) else None
    if isinstance(body, dict):
        for step, value in (body.get("phase_product") or {}).items():
            if isinstance(value, dict) and value == {"backend": fo.DEFAULT} and step in fo.STEPS:
                out.setdefault(step, fo.DEFAULT)
        for family, value in (body.get("qft") or {}).items():
            if isinstance(value, dict) and value.get(fo.ROTATION_FIELD) == fo.DEFAULT:
                out.setdefault(family, fo.DEFAULT)
    return dict(sorted(out.items()))


# ---- the leaf beside the hybrid with a Step 4 method (H5). These two bodies are `full_leaf_overlay._rotations_hybrid` and
# `_cma_hybrid` with the one statement that refuses a `step4` method removed (`pytests/test_hybrid_compose.py` derives them from
# the frozen source and compares), so a step named there is priced exactly as steps 1, 2 and 5 are.
def _leaf_ns():
    from . import full_leaf_overlay as fl
    return fl



def _rotations_hybrid_step4(P, full, view_full, leaf, *, fallback, readout):
    fo = _fo()
    h = view_full.get("hybrid")
    need(h is not None, "R:leaf-route", "the hybrid's projection is not on the view")
    route = fo.HYBRID_ROUTES.get(h.get("mode"))
    need(route == f"hybrid-{readout}", "R:leaf-route", f"the hybrid projection {h.get('mode')!r} is not the {readout} run")
    families_named, steps_named, glob = _split_fallback(fallback)
    scopes, leaf_keys = _hybrid_leaf_scopes(h, leaf["method"], families_named, steps_named, glob, readout)
    base = dict(h)
    detail, terms = _methods_on(base, scopes, route, leaf_keys)
    classes = {k: int(scopes[k]["rotations"]) for k in leaf_keys}
    return _rotations_block(leaf, base, detail, terms, classes, leaf_keys, route)


def _cma_hybrid_step4(P, full, view_full, leaf, bound, fallback):
    """The CMA leaf beside the HRS-PP-hybrid: one group per leaf census row (and the coherent exponent IQFT), exact turns
    on its native `qft` rows and the IQFT, the worst-case-angle bound on the others (their exact turns are not derived);
    one division of the
    pool over the hybrid's own claims (family allowances, b_CT, b_cmp) and the groups'; one register."""
    fo = _fo()
    from . import hybrid_census as hc
    h = view_full.get("hybrid")
    need(h is not None, "R:leaf-route", "the hybrid's projection is not on the view")
    readout = bound.readout
    route = fo.HYBRID_ROUTES.get(h.get("mode"))
    need(route == f"hybrid-{readout}", "R:leaf-route", f"the hybrid projection {h.get('mode')!r} is not the {readout} run")
    families_named, steps_named, glob = _split_fallback(fallback)
    R = int(h["rounds"])
    named_slots = {s for f in families_named for s in hc.QFT_FAMILY_SLOTS[f]
                   + (hc.QFT_FAMILY_SLOTS["cmpScaled"] if f == "comparator" else ())}
    named_slots |= {s for st in steps_named for s in fo.HYBRID_STEP_SLOTS[st]}
    member_slots = {m["slot"] for e in (h.get("families") or {}).values() for m in e["members"]}
    templates = ("qft", "scaled_qft", "approx_qft") + HYBRID_PRODUCT_TEMPLATES
    rows = [r for r in h["census"] if r["template"] in templates and r["slot"] not in named_slots | member_slots]
    k = leaf["maxLeafBits"]
    row_leaves = {r["slot"]: hybrid_row_leaves(P, full, r) for r in rows}
    occurrences = {f"hybrid:{r['slot']}": _occurrences(_shapes_of(row_leaves[r["slot"]][1]), R * int(r["perRound"]), k)
                   for r in rows if not _all_wide(row_leaves[r["slot"]][1], k)}
    iqft_wide = readout == "coherent" and _all_wide(_twiddles_of(P, full, int(full["widths"]["xW"])), k)
    if readout == "coherent" and not iqft_wide:
        occurrences["hybrid:iqft"] = _occurrences(_shapes_of(_twiddles_of(P, full, int(full["widths"]["xW"]))), 1, k)
    need(occurrences, "R:leaf-cma-none", f"max_leaf_bits {k} leaves no catalytic leaf anywhere in the run")
    shares = group_allowances(leaf, occurrences)
    groups = []
    wide_rows = {}
    for r in rows:
        angle, what, controlled = row_leaves[r["slot"]]
        label = f"hybrid:{r['slot']}"
        if label not in shares:
            wide_rows[label] = R * int(r["perRound"]) * int(r["rotations"])
            continue
        me, allowance = shares[label]
        g = group_plan(label, calls=R * int(r["perRound"]), max_error=me, allowance=allowance,
                       cutoff=leaf["maxLeafBits"], controlled=controlled,
                       **({"leaves": what} if angle == EXACT else {"shapes": what}))
        groups.append((label, dict(g, slot=r["slot"], template=r["template"]), "hybridRow"))
    if readout == "coherent" and iqft_wide:
        wide_rows["hybrid:iqft"] = int(h["iqftRotations"])
    elif readout == "coherent":
        xW = int(full["widths"]["xW"])
        leaves = _twiddles_of(P, full, xW)
        need(sum((lx + lz) * m for (_t, lx, lz), m in leaves.items()) == int(h["iqftRotations"]), "R:leaf-cma-census",
             "the coherent exponent IQFT's twiddle leaves are not its rotations")
        me, allowance = shares["hybrid:iqft"]
        g = group_plan("hybrid:iqft", leaves=leaves, calls=1, max_error=me, allowance=allowance,
                       cutoff=leaf["maxLeafBits"])
        groups.append(("hybrid:iqft", dict(g, slot="iqft", template="qft"), "hybridRow"))
    need(groups or wide_rows, "R:leaf-no-site", "every PhaseProduct leaf site of the hybrid is overridden")
    base = int(h["TBase"]) + sum(g["shellDeltaT"] + g["rowsT"] for _k, g, _kind in groups)
    rotations = int(h["rotations"]) - sum(g["sitesRemoved"] for _k, g, _kind in groups)
    full_scopes, leaf_keys = _hybrid_leaf_scopes(h, fo.DEFAULT, families_named, steps_named, glob, readout)
    scopes = {k: v for k, v in full_scopes.items() if k not in leaf_keys}
    need({f"hybrid:{g['slot']}" for _k, g, _kind in groups} | set(wide_rows) == set(leaf_keys), "R:leaf-census",
         "the CMA groups are not the hybrid's leaf sites")
    for k, n in wide_rows.items():
        scopes[f"wide:{k}"] = {"rotations": int(n), "method": leaf["rest"],
                               "construction": "every leaf wider than max_leaf_bits"}
    for k, g, _kind in groups:
        if g["rotationSites"]:
            scopes[f"wide:{k}"] = {"rotations": int(g["rotationSites"]), "method": leaf["rest"],
                                   "construction": "leaves wider than max_leaf_bits"}
    led = h["budget"]["ledger"]
    claims = {"qftFamilies": Fraction(h["budget"]["allowances"]), "hybridCT": Fraction(led["hybridCT"]),
              "comparator": Fraction(led["comparator"])}
    b_f = int(h["catalyst"]["b"]) if h.get("catalyst") else 0

    def qubits_of(b):
        terms = dict(h["timeline"]["designedTerms"])
        iqft = 0
        for _k, g, _kind in groups:
            if g["slot"] == "iqft":
                iqft = int(g["leafQubits"])
            else:
                need(g["slot"] in terms, "R:qubits", f"hybrid row {g['slot']} has no timeline term")
                terms[g["slot"]] = int(terms[g["slot"]]) + int(g["leafQubits"])
        candidates = [bound.peak_extra + int(h["workspaceQubits"]), *terms.values()]
        if readout == "coherent":
            candidates.append(int(bound.exponent_qft_peak) + iqft)
        new_peak = max(candidates)
        return bound.base + new_peak + b, new_peak - bound.peak_extra, bound.base + bound.peak_extra

    return _cma_finish(route=route, leaf=leaf, base=base, rotations=rotations, claims=claims,
                       bounds_fixed=sum(claims.values(), Fraction(0)), groups=groups, b_other=b_f, qubits_of=qubits_of,
                       scopes=scopes, glob=glob, extra_params={"hybridT": float(h["T"]), "hybridQubits": int(h["qubits"])},
                       evidence={"groups": {k: g for k, g, _kind in groups}},
                       wide={k: (n, EXACT if k == "hybrid:iqft" else row_leaves[k[len("hybrid:"):]][0])
                             for k, n in wide_rows.items()})


def leaf_price(P, full, view_full, leaf, *, design=None, measured: bool = False, hybrid=None, fallback=None):
    """`full_leaf_overlay.price` for a leaf beside the hybrid whose methods name `step4`; every other request is the
    frozen `price`. `{"leaf", "expected", "detail"}` as there."""
    fl = _leaf_ns()
    fo = _fo()
    families_named, steps_named, glob = fl._split_fallback(fallback)
    if hybrid is None or steps_named.get("step4", fo.DEFAULT) == fo.DEFAULT:
        return fl.price(P, full, view_full, leaf, design=design, measured=measured, hybrid=hybrid, fallback=fallback)
    lf = fl.leaf_of(leaf)
    fl._check(full)
    need("aqft" not in view_full, "R:leaf-aqft", "a PhaseProduct leaf beside an approximate-QFT driver is not priced")
    need("primitive" not in view_full, "R:leaf-twice", "a PhaseProduct leaf beside a full-board primitive")
    need(design is None, "R:leaf-route", "the hybrid carries its own design")
    need(measured == (hybrid.readout == "measured"), "R:leaf-route", "a measured hybrid is priced beside the measured readout")
    need(view_full.get("hybrid") is not None, "R:leaf-route", "the hybrid's projection is not on the view")
    if lf["form"] == "cma":
        return _cma_hybrid_step4(P, full, view_full, lf, hybrid, fallback)
    return _rotations_hybrid_step4(P, full, view_full, lf, fallback=fallback, readout=hybrid.readout)


def leaf_project(P, full, view_full, leaf, *, design=None, measured: bool = False, hybrid=None, fallback=None):
    return leaf_price(P, full, view_full, leaf, design=design, measured=measured, hybrid=hybrid, fallback=fallback)["leaf"]
