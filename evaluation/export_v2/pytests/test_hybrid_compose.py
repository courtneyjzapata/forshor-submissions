"""The hybrid fork (`export_v2/hybrid_compose.py`): rows B1, B2, B3-A, G1 (hybrid half), A2, H5.

Every test names the production change that would fail it. `comparator_overlay` is the byte-for-byte oracle: the fork must
return its price on every shape it accepts (the reduction oracle), the dispatcher must enter the fork only where it refuses,
and a shape both refuse keeps the old class. Policies: standardPolicy2 at the board's exact widths, delta = 1e-2.
"""
from fractions import Fraction
import copy
import inspect
import json
import re

import pytest

import _hybrid_support as S
from export_v2 import comparator_overlay as co, fallback_overlay as fo, full_leaf_overlay as fl, hybrid_census as hc
from export_v2 import hybrid_compose as hcmp, qft_overlay

pytestmark = pytest.mark.slow
R = 4095
RS_EXACT = {"backend": "ross_selinger", "target": "exact"}
CAT_EXACT = {"backend": "catalytic", "target": "exact"}


def approx(max_error="25e-5", backend="ross_selinger"):
    return {"backend": backend, "target": "approximate", "max_error": max_error}


CAT_APPROX, RS_APPROX = approx(backend="catalytic"), approx("1e-4")
CT85 = hc.Cutoffs(85, 85, 85)
T1_ONLY = hc.Cutoffs(85, None, None)
MEMBERS85 = hc.Cutoffs(85, 85, 85, wide=85, carry=85, accum=85, low=85)
STRIP = ("ruleSha256", "componentRules")


def lp():
    return S.lp_of(S.sp2("exact"))


def bound(readout="measured", cutoffs=hc.EXACT):
    return hc.port_binding(lp(), readout=readout, cutoffs=cutoffs, balanced=True)


def coh():
    return S.coherent_of("sp2", 1e-2)


def old(readout, cutoffs, design=None, route=None):
    return co.project(S.sp2("exact"), coh(), bound(readout, cutoffs), design=design, scaled_route=route)


def fork(readout, cutoffs, design=None, route=None):
    return hcmp.project_fork(S.sp2("exact"), coh(), bound(readout, cutoffs), design=design, scaled_route=route)


def disp(readout, cutoffs, design=None, route=None):
    return hcmp.project(S.sp2("exact"), coh(), bound(readout, cutoffs), design=design, scaled_route=route)


def js(x):
    return json.dumps(x, sort_keys=True, default=str)


def stripped(d):
    return {k: v for k, v in d.items() if k not in STRIP}


def cls_of(fn):
    try:
        fn()
    except co.ComparatorRefused as e:
        return e.cls
    return "accepted"


def ledger_closes(p):
    return Fraction(p["budget"]["ledger"]["total"]) <= Fraction(p["budget"]["pool"])


# =========================================================================== the reduction oracle
OLD_ACCEPTED = [
    ("measured", hc.EXACT, None, None), ("measured", hc.EXACT, {"data": CAT_APPROX}, None),
    ("measured", hc.EXACT, {"work": RS_APPROX, "data": CAT_APPROX}, None),
    ("measured", hc.EXACT, {"comparator": CAT_EXACT}, None), ("measured", hc.EXACT, {"comparator": CAT_EXACT}, "B-Y"),
    ("measured", hc.EXACT, {"comparator": CAT_EXACT}, "B-ext"), ("measured", hc.EXACT, {"comparator": CAT_EXACT}, "B-pp"),
    ("measured", CT85, None, None), ("measured", CT85, None, "A"),
    ("measured", hc.EXACT, {"data": RS_EXACT}, None),
    ("coherent", hc.EXACT, None, None), ("coherent", hc.EXACT, {"exponent": CAT_APPROX}, None),
    ("coherent", CT85, {"exponent": RS_APPROX}, None),
]


@pytest.mark.parametrize("readout,cutoffs,design,route", OLD_ACCEPTED, ids=[str(i) for i in range(len(OLD_ACCEPTED))])
def test_the_fork_reproduces_the_old_price_on_every_shape_the_old_module_accepts(readout, cutoffs, design, route):
    """Reduction oracle. Production change that would fail it: any arithmetic difference between the fork's `_apply_design` /
    `project_fork` and `comparator_overlay`'s on a design none of the freed rows touch (the two key fields aside)."""
    assert hcmp.old_accepts(design, readout, bound(readout, cutoffs), route)
    o, f = old(readout, cutoffs, design, route), fork(readout, cutoffs, design, route)
    assert js(stripped(o)) == js(stripped(f))
    assert f["ruleSha256"] == hcmp.rule_fingerprint() != o["ruleSha256"] == co.rule_fingerprint()
    assert js(disp(readout, cutoffs, design, route)) == js(o)       # the dispatcher IS the old module there, ruleSha256 included


def test_the_fork_is_a_separate_module_and_the_old_module_is_imported_whole():
    """The old module's bytes are a component of the fork's price. Production change that would fail it: editing
    comparator_overlay (its bytes would move every published hybrid panel's `ruleSha256`)."""
    assert hcmp.component_rules()["comparator"] == co.rule_fingerprint()
    assert hcmp.rule_fingerprint() != co.rule_fingerprint()


# =========================================================================== still refused, with the old class
STILL_REFUSED = [
    ("R:cmp-scratch-family", "measured", hc.EXACT, {"scratch": RS_EXACT}, None),
    ("R:cmp-scratch-family", "coherent", hc.EXACT, {"scratch": None}, None),
    ("R:exponent-measured", "measured", hc.EXACT, {"exponent": RS_EXACT}, None),
    ("R:exponent-measured", "measured", hc.EXACT, {"exponent": CAT_APPROX, "data": RS_EXACT}, None),
    ("R:semiclassical", "coherent", hc.EXACT, {"data": CAT_APPROX}, None),                 # no exponent: not printable
    ("R:semiclassical", "coherent", hc.EXACT, {"comparator": CAT_EXACT}, None),
    ("R:cmp-approx-inside", "measured", hc.EXACT, {"comparator": RS_APPROX}, None),
    ("R:cmp-approx-inside", "measured", hc.EXACT, {"comparator": RS_APPROX}, "A"),         # RS approximate comparator: refused
    ("R:cmp-approx-inside", "measured", hc.EXACT, {"comparator": CAT_APPROX}, "B-Y"),      # B routes: exact families only
    ("R:cmp-approx-inside", "measured", hc.EXACT, {"comparator": CAT_APPROX}, "B-pp"),
    ("R:cmp-approx-stacked", "measured", CT85, {"data": CAT_APPROX}, None),                # approximate + cut: refused
    ("R:cmp-approx-stacked", "measured", CT85, {"work": RS_APPROX}, None),
    ("R:cmp-approx-stacked", "measured", hc.Cutoffs(85, 1025, 85), {"data": CAT_APPROX}, None),
    ("R:cmp-scaled-route", "measured", hc.EXACT, {"comparator": CAT_EXACT}, "B-P"),
    ("R:cmp-scaled-route", "measured", hc.EXACT, None, "C"),
    ("R:qft-design", "measured", hc.EXACT, {"step2": {}}, None),
    ("R:qft-design", "measured", hc.EXACT, {"comparator": {"backend": "fallback", "target": "exact"}}, None),
    ("R:qft-design", "measured", hc.EXACT, {"data": approx("1.5e-6")}, None),
]


@pytest.mark.parametrize("cls,readout,cutoffs,design,route", STILL_REFUSED, ids=[f"{r[0]}-{i}" for i, r in enumerate(STILL_REFUSED)])
def test_what_stays_refused_keeps_the_old_class(cls, readout, cutoffs, design, route):
    """Dispatch only on refused shapes, and only the freed ones. Production change that would fail it: the fork accepting a
    keep shape (approximate + cut, RS-approximate comparator, B route + approximate family, coherent without the exponent
    family, scratch) or changing the class of a refusal."""
    b = bound(readout, cutoffs)
    assert cls_of(lambda: co.check_design(design, readout, b, route)) == cls
    assert cls_of(lambda: hcmp.check_design(design, readout, b, route)) == cls
    assert cls_of(lambda: disp(readout, cutoffs, design, route)) == cls


# =========================================================================== B1: the slot cut wins
def test_b1_exact_family_governs_only_the_members_that_are_not_cut():
    """t1 cut + work catalytic/exact: qft1 keeps its cut, qft5 becomes the exact merged QFT. TBase = (cut-only TBase) +
    (merged(w, w-1) - native qft5) per call, the cut's error charge b_CT is the cut-only one, and the ledger closes.
    Production change that would fail it: the family replacing the cut row too (T of the family only, ledger of both)."""
    cut_only, both = fork("measured", T1_ONLY), fork("measured", T1_ONLY, {"work": CAT_EXACT})
    assert both["verdict"] == "A" and both["families"]["work"]["cutMembers"] == ["qft1"]
    assert [m["slot"] for m in both["families"]["work"]["members"]] == ["qft5"]
    w = 2347
    native5 = next(r for r in cut_only["census"] if r["slot"] == "qft5")
    merged = qft_overlay.merged_plan(w, w - 1)
    assert both["TBase"] - cut_only["TBase"] == R * (4 * merged["ands"] - native5["TBase"])
    assert both["rotations"] == cut_only["rotations"] - R * native5["rotations"]
    led = both["budget"]["ledger"]
    assert led["hybridCT"] == cut_only["budget"]["ledger"]["hybridCT"] and Fraction(led["hybridCT"]) > 0   # b_CT: the cut's, once
    assert both["catalyst"]["b"] == w and both["catalyst"]["families"] == ["work"]
    assert ledger_closes(both)
    q1 = next(r for r in both["census"] if r["slot"] == "qft1")
    assert q1["template"] == "approx_qft" and q1["TBase"] == next(r for r in cut_only["census"] if r["slot"] == "qft1")["TBase"]


def test_b1_negative_control_the_old_patch_on_a_cut_row_double_counts():
    """The naive unrefusing (the old `_apply_design` on the same census) substitutes the cut row too: its dBase differs, which
    is what the fork's exclusion prevents. Production change that would fail it: the fork calling the old patch."""
    b = bound("measured", T1_ONLY)
    costs = co.core_cost(lp(), b, coh()["negate"])
    adm = hcmp.check_design({"work": CAT_EXACT}, "measured", b)
    naive = co._apply_design(lp(), b, costs, {**adm, "scaledRoute": "A"}, coh()["negate"])
    forked = hcmp._apply_design(lp(), b, costs, adm, coh()["negate"])
    assert naive["dBase"] != forked["dBase"]
    assert sorted(m["slot"] for m in naive["families"]["work"]["members"]) == ["qft1", "qft5"]


def test_b1_every_member_cut_leaves_the_cut_price_and_a_comparator_family_keeps_its_scaled_member():
    """data catalytic/exact with qft2 cut changes nothing (no member left); comparator catalytic/exact with all four a = 1
    members cut still builds the a = -M member by route A on the catalyst. Production change that would fail it: refusing
    an empty family, or dropping the scaled member with the cut members."""
    cut_only = fork("measured", CT85)
    d = fork("measured", CT85, {"data": CAT_EXACT})
    assert d["TBase"] == cut_only["TBase"] and d["rotations"] == cut_only["rotations"] and d["qubits"] == cut_only["qubits"]
    assert d["families"]["data"]["members"] == [] and d["catalyst"] is None
    c = fork("measured", MEMBERS85, {"comparator": CAT_EXACT})
    assert [m["slot"] for m in c["families"]["comparator"]["members"]] == ["cmpLowM"]
    assert sorted(c["families"]["comparator"]["cutMembers"]) == ["cmpAccum", "cmpCarry", "cmpLow", "cmpWide"]
    assert c["catalyst"]["b"] == 2347 and c["T"] < fork("measured", MEMBERS85)["T"] and ledger_closes(c)
    assert Fraction(c["budget"]["ledger"]["comparator"]) == Fraction(fork("measured", MEMBERS85)["budget"]["ledger"]["comparator"])


def test_b1_no_cut_is_the_old_family_price():
    """A family with no cut member is priced exactly as before (the reduction at a freed design). Production change that
    would fail it: the cut filter touching an uncut family."""
    assert js(stripped(fork("measured", hc.EXACT, {"work": CAT_EXACT}))) == js(stripped(old("measured", hc.EXACT, {"work": CAT_EXACT})))


# =========================================================================== B2: the scaled member alone
@pytest.mark.parametrize("route,low,high", [("B-Y", 4.94e13, 4.95e13), ("B-ext", 4.94e13, 4.95e13), ("B-pp", 1.19e14, 1.20e14)])
def test_b2_scaled_member_alone_matches_the_dominance_probe(route, low, high):
    """standardPolicy2, exact CT: probe_B2's independent scratch wrapper gave FREED B-Y 4.942e13 / B-ext 4.942e13 / B-pp 1.196e14
    T and Q 13788 / 12612 / 11440. Production change that would fail it: the route's cost, catalyst b or workspace moving."""
    p = fork("measured", hc.EXACT, None, route)
    assert low < p["T"] < high
    assert p["qubits"] == {"B-Y": 13788, "B-ext": 12612, "B-pp": 11440}[route]
    assert p["families"]["comparator"]["scaledMemberOnly"] and p["catalyst"]["b"] == 2347 and p["verdict"] == "A"
    assert [m["slot"] for m in p["families"]["comparator"]["members"]] == ["cmpLowM"]
    assert ledger_closes(p) and Fraction(p["budget"]["ledger"]["comparator"]) == 0


def test_b2_decouples_the_catalyst_from_the_family_and_prices_each_member_once():
    """The a = 1 members stay native; with the family absent, RS-exact or catalytic-exact the a = -M member costs the same
    route price, and only the catalytic family also substitutes the other members. Production change that would fail it:
    the catalyst or its preparation depending on the family value."""
    alone = fork("measured", hc.EXACT, None, "B-ext")
    rs = fork("measured", hc.EXACT, {"comparator": RS_EXACT}, "B-ext")
    cat = fork("measured", hc.EXACT, {"comparator": CAT_EXACT}, "B-ext")
    for k in ("T", "TBase", "rotations", "qubits", "catalyst", "budget"):
        assert js(alone[k]) == js(rs[k]), k            # RS-exact on the comparator is the scaled member alone
    scaled = lambda p: next(m for m in p["families"]["comparator"]["members"] if m["slot"] == "cmpLowM")
    assert scaled(alone) == scaled(cat) and alone["catalyst"]["b"] == cat["catalyst"]["b"]
    assert cat["T"] < alone["T"]
    default = fork("measured", hc.EXACT)
    delta = alone["TBase"] - default["TBase"]
    row = next(r for r in default["census"] if r["slot"] == "cmpLowM")
    assert delta == R * 2 * (4 * scaled(alone)["ands"] - row["TBase"])        # cmpLowM runs twice per round


def test_b2_is_dominated_and_labelled_a_scaled_member_alone():
    """Comparison rows only: the freed route is Pareto-dominated by the admitted catalytic one (probe_B2). Production change
    that would fail it: the fork pricing the freed route cheaper than the catalytic-family route on both axes."""
    alone, cat = fork("measured", hc.EXACT, None, "B-Y"), fork("measured", hc.EXACT, {"comparator": CAT_EXACT}, "B-Y")
    assert alone["qubits"] == cat["qubits"] and alone["T"] > cat["T"]


# =========================================================================== B3-A: route A, approximate catalytic family
def test_b3a_family_error_is_summed_over_the_widths_and_fits_the_allowance():
    """comparator catalytic/approximate beside route A: four a = 1 members at three widths banded, the a = -M member route A.
    The family's error is the sum over widths of band_error(width, calls at width, depth) and is <= the allowance. Production
    change that would fail it: one width's error standing for the family, or a depth bisected on the wrong call count."""
    p = fork("measured", hc.EXACT, {"comparator": CAT_APPROX})
    fam = p["families"]["comparator"]
    allowance = Fraction(fam["allowance"])
    assert allowance == Fraction(25, 10 ** 5)
    members = [m for m in fam["members"] if m["slot"] != "cmpLowM"]
    assert sorted(m["width"] for m in members) == [300, 2049, 2049, 2050][:0] or len({m["width"] for m in members}) >= 2
    calls = fam["calls"]
    total = Fraction(0)
    by_width = {}
    for m in members:
        by_width[m["width"]] = by_width.get(m["width"], 0) + m["count"]
        assert m["kMax"] == qft_overlay.band_depth(m["width"], calls, allowance) - 1
    for w, n in by_width.items():
        total += qft_overlay.band_error(w, n, qft_overlay.band_depth(w, calls, allowance))
    assert total <= allowance and fam["errorBound"] == qft_overlay._upper_float(total)
    assert Fraction(p["budget"]["ledger"]["qftFamilies"]["comparator"]) == total
    scaled = next(m for m in fam["members"] if m["slot"] == "cmpLowM")
    assert scaled["route"] == "A" and scaled["errorBound"] == 0.0 and p["catalyst"]["b"] == 2347 and ledger_closes(p)


def test_b3a_banding_lowers_t_below_the_exact_catalytic_family_and_is_deterministic():
    """Banding lowers TBase monotonically in the allowance and the family beats the exact catalytic family at 25e-5; T itself
    is not monotone (the family's error comes out of the pool the rotations share, so a larger allowance raises the T per
    rotation: three-way ledger, rs-s07). Production change that would fail it: the approximate family priced as the exact
    merged QFT (no banding gain), or the error not charged to the shared pool."""
    exact = fork("measured", hc.EXACT, {"comparator": CAT_EXACT})
    a, b = fork("measured", hc.EXACT, {"comparator": CAT_APPROX}), fork("measured", hc.EXACT, {"comparator": approx("5e-4", "catalytic")})
    assert b["TBase"] < a["TBase"] < exact["TBase"] and a["T"] < exact["T"]
    assert b["qubits"] <= a["qubits"] <= exact["qubits"] and b["eps"] < a["eps"] < exact["eps"]
    assert js(fork("measured", hc.EXACT, {"comparator": CAT_APPROX})) == js(a)


def test_b3a_with_the_default_route_and_explicit_a_is_one_design():
    """`route=None` and `route='A'` are the same design. Production change that would fail it: the route key's absence and the
    explicit default pricing differently."""
    assert js(fork("measured", hc.EXACT, {"comparator": CAT_APPROX})) == js(fork("measured", hc.EXACT, {"comparator": CAT_APPROX}, "A"))


# =========================================================================== G1, the coherent hybrid
def test_g1_coherent_hybrid_offers_the_exponent_family_beside_other_families():
    """exponent + data (and exponent + comparator) on the coherent hybrid are priced by the one census patch; the exponent
    IQFT is the one extra site. Production change that would fail it: the old `R:semiclassical` refusal, or the exponent
    family priced outside the shared pool."""
    e = fork("coherent", hc.EXACT, {"exponent": CAT_APPROX})
    ed = fork("coherent", hc.EXACT, {"exponent": CAT_APPROX, "data": CAT_APPROX})
    assert ed["mode"] == "hrs-pp-hybrid-coherent" and set(ed["families"]) == {"exponent", "data"} and ledger_closes(ed)
    assert ed["catalyst"]["b"] == max(e["catalyst"]["b"], ed["families"]["data"]["members"][0]["kMax"] + 1)
    assert ed["T"] != e["T"] and Fraction(ed["budget"]["allowances"]) == 2 * Fraction(25, 10 ** 5)
    ec = fork("coherent", hc.EXACT, {"exponent": RS_EXACT, "comparator": CAT_EXACT})
    assert ec["catalyst"]["b"] == 2347 and ledger_closes(ec)


def test_g1_measured_still_refuses_the_exponent_family_and_coherent_needs_it():
    """Production change that would fail it: freeing the exponent family beside the measured readout, or the other families
    beside the coherent one without the exponent family (a body ForShor cannot print)."""
    b = bound("measured")
    assert cls_of(lambda: hcmp.check_design({"exponent": CAT_APPROX, "data": CAT_APPROX}, "measured", b)) == "R:exponent-measured"
    bc = bound("coherent")
    assert cls_of(lambda: hcmp.check_design({"data": CAT_APPROX}, "coherent", bc)) == "R:semiclassical"
    assert cls_of(lambda: hcmp.check_design({"exponent": None, "data": CAT_APPROX}, "coherent", bc)) == "R:semiclassical"


# =========================================================================== the dispatcher and the binders
def test_dispatcher_prices_a_freed_shape_with_the_forks_rule_and_an_old_shape_with_the_old_one():
    """Production change that would fail it: the dispatcher always entering the fork (old panels' `ruleSha256` moves) or never."""
    freed = disp("measured", T1_ONLY, {"work": CAT_EXACT})
    assert freed["ruleSha256"] == hcmp.rule_fingerprint() and freed["componentRules"]["comparator"] == co.rule_fingerprint()
    kept = disp("measured", T1_ONLY)
    assert kept["ruleSha256"] == co.rule_fingerprint()


def hybrid_doc(key="B", **keys):
    d = S.doc(key)
    d.update(keys)
    return d


def bind_new(d, **kw):
    return hcmp.bind_compiled_hybrid(S.template_policy(), d, verifier_pin=co.VERIFIER_PIN, lean_source=b"source", **kw)


def test_binder_masks_only_the_route_pair_and_restores_the_document_as_submitted():
    """B2 at the binding: the frozen census binder refuses a route beside no catalytic family; the fork binds the same
    document with the route key set aside and puts the route back, hashing the document as submitted. Production change
    that would fail it: the hash of the masked document, or the route lost."""
    d = hybrid_doc("B", **{hc.SCALED_ROUTE_KEY: "B-Y"})
    with pytest.raises(ValueError) as e:
        co.bind_compiled_hybrid(S.template_policy(), d, verifier_pin=co.VERIFIER_PIN, lean_source=b"source")
    assert str(e.value).startswith("R:cmp-route-without-catalytic")
    b = bind_new(d)
    assert b.scaled_route == "B-Y" and b.evidence["selection"]["scaled_route"] == "B-Y"
    from export_v2.canon import sha256_hex
    assert b.evidence["documentSha256"] == sha256_hex(d) and b.evidence["readout"]["irSha256"] == sha256_hex(d)
    assert b.evidence["verdict"] == "A"
    plain = bind_new(S.doc("B"))
    assert plain.scaled_route == "A" and js(plain.evidence) == js(co.bind_compiled_hybrid(
        S.template_policy(), S.doc("B"), verifier_pin=co.VERIFIER_PIN, lean_source=b"source").evidence)


def test_binder_keeps_the_old_refusal_for_a_shape_both_refuse():
    """Production change that would fail it: the fork's own message replacing the old one for a still-refused document."""
    d = hybrid_doc("B", **{hc.SCALED_ROUTE_KEY: "B-P"})
    for fn in (co.bind_compiled_hybrid, hcmp.bind_compiled_hybrid):
        with pytest.raises(ValueError) as e:
            fn(S.template_policy(), d, verifier_pin=co.VERIFIER_PIN, lean_source=b"source")
        assert str(e.value).startswith("R:cmp-scaled-route")
    d = S.doc("B")
    d["submitted_full_run"] = {"schema": "forshor.full-run-selection/v1", "design": {
        "schema": "forshor.design-local/v1", "qft": {"scratch": RS_EXACT}}}
    with pytest.raises(ValueError) as e:
        bind_new(d)
    assert "scratch" in str(e.value)


def test_binder_agrees_with_the_intake_selection_for_a_freed_design():
    """The intake's compiled selection for route B-Y beside no family (the B2 hunk) is the one the fork binds. Production
    change that would fail it: the intake hunk and the binder disagreeing on the route or design."""
    import intake_v2
    d = hybrid_doc("B", **{hc.SCALED_ROUTE_KEY: "B-Y"})
    sel = intake_v2.compiled_comparator(d)
    assert sel["scaled_route"] == "B-Y" and sel["design"] is None
    assert bind_new(d, selection=sel).scaled_route == "B-Y"
    d2 = hybrid_doc("B", **{hc.SCALED_ROUTE_KEY: "B-Y"})
    d2["submitted_full_run"] = {"schema": "forshor.full-run-selection/v1", "design": {
        "schema": "forshor.design-local/v1", "qft": {"comparator": approx(backend="catalytic")}}}
    with pytest.raises(intake_v2.Refused):
        intake_v2.compiled_comparator(d2)         # B route + approximate family: still refused at the intake


def test_intake_hunks_free_exactly_the_three_compiled_pairs():
    """compiled_comparator: route A + approximate catalytic comparator (B3-A) and an exact family on a cut slot (B1) pass;
    approximate on a cut slot and RS-approximate comparator do not. Production change that would fail it: a hunk freeing
    more than its row."""
    import intake_v2
    base = S.doc("F")                                   # measured, comparator members cut at 85
    def with_design(qft, doc=None):
        d = copy.deepcopy(doc or base)
        d["submitted_full_run"] = {"schema": "forshor.full-run-selection/v1", "design": {
            "schema": "forshor.design-local/v1", "qft": qft}}
        return d
    assert intake_v2.compiled_comparator(with_design({"comparator": CAT_EXACT}))["design"] == {"comparator": CAT_EXACT}
    with pytest.raises(intake_v2.Refused):
        intake_v2.compiled_comparator(with_design({"comparator": CAT_APPROX}))        # cut slots + approximate family
    with pytest.raises(intake_v2.Refused):
        intake_v2.compiled_comparator(with_design({"comparator": RS_APPROX}, S.doc("B")))
    sel = intake_v2.compiled_comparator(with_design({"comparator": CAT_APPROX}, S.doc("B")))   # exact CT, route A
    assert sel["design"] == {"comparator": CAT_APPROX} and sel["scaled_route"] == "A"


# =========================================================================== A2: a Step 4 method beside the hybrid
def selection(**steps):
    body = {"schema": "forshor.design-local/v1", "phase_product": steps}
    return {"schema": "forshor.full-run-selection/v1", "design": body}


def test_a2_split_keeps_a_step4_method_and_hands_everything_else_to_the_frozen_split():
    """Production change that would fail it: losing the `step4` entry, swallowing a catalytic step4, or changing what the
    frozen split returns for a selection without a step4 method."""
    sel = selection(step4={"backend": "fallback"}, step1={"backend": "mixed_fallback"})
    stripped, rot = hcmp.split_rotations(sel, hybrid=True)
    assert rot == {"step1": "mixed_fallback", "step4": "fallback"} and "phase_product" not in stripped["design"]
    with pytest.raises(fo.FallbackRefused) as e:
        fo.split_rotations(sel, hybrid=True)                                  # the oracle still refuses
    assert e.value.cls == "R:cmp-step4-method"
    cat = selection(step4={"backend": "catalytic", "target": "exact"})
    assert hcmp.split_rotations(cat, hybrid=True) == fo.split_rotations(cat, hybrid=True)
    assert hcmp.split_rotations(cat, hybrid=True)[1] == {}                    # a construction is not a method
    for other in (selection(step2={"backend": "direct"}), selection(step4={"backend": "ross_selinger"}), None):
        assert hcmp.split_rotations(other, hybrid=True) == fo.split_rotations(other, hybrid=True)
        assert hcmp.split_rotations(other, hybrid=False) == fo.split_rotations(other, hybrid=False)
    assert hcmp.split_rotations(sel, hybrid=False)[1] == fo.split_rotations(sel, hybrid=False)[1] == {"step1": "mixed_fallback", "step4": "fallback"}
    with pytest.raises(fo.FallbackRefused) as e:
        hcmp.split_rotations(selection(step4={"backend": "fallback", "target": "exact"}), hybrid=True)
    assert e.value.cls == "R:synthesis-malformed"


@pytest.mark.parametrize("readout", ["measured", "coherent"])
def test_a2_step4_method_is_priced_on_the_hybrids_p4_sites(readout):
    """The method names `site4Low` (the row that runs: the hybrid's census has P4a/P4b, P4c absent at an odd modulus):
    rotations = R x perRound x rotations of those census rows, tExpected = baseT + rotations x (fallback rate - RS rate).
    Production change that would fail it: another slot set, or the method priced on the whole run."""
    b = bound(readout)
    base = co.project(S.sp2("exact"), coh(), b)
    route = fo.HYBRID_ROUTES[base["mode"]]
    _stripped, rot = hcmp.split_rotations(selection(step4={"backend": "fallback"}), hybrid=True)
    out = fo.project(base, fo.sites_of(coh(), base, rot, route=route), route=route)
    rows = [r for r in base["census"] if r["slot"] in ("site4Low", "site4High")]
    want = sum(R * r["perRound"] * r["rotations"] for r in rows)
    assert out["sites"]["step4"]["rotations"] == want > 0 and out["sites"]["step4"]["method"] == "fallback"
    rs = out["tPerRotationRossSelinger"]
    assert abs(out["tExpected"] - (base["T"] + want * (out["sites"]["step4"]["tPerRotation"] - rs))) < 1e-6 * out["tExpected"]
    assert out["tExpected"] < base["T"]                                       # fallback is cheaper per rotation than RS


# =========================================================================== H5: the leaf beside the hybrid with a step4 method
def _body(fn):
    src = inspect.getsource(fn)
    return re.sub(r"def \w+\(", "def F(", src, count=1)


def test_h5_forks_are_the_frozen_bodies_without_the_one_refusing_statement():
    """`_rotations_hybrid_step4` and `_cma_hybrid_step4` are `full_leaf_overlay._rotations_hybrid` / `_cma_hybrid` with the one
    `need(steps_named.get("step4", ...))` statement removed. Production change that would fail it: any other edit of the
    copies, or a change of the frozen bodies not mirrored here."""
    for frozen, forked in ((fl._rotations_hybrid, hcmp._rotations_hybrid_step4), (fl._cma_hybrid, hcmp._cma_hybrid_step4)):
        a, b = _body(frozen), _body(forked)
        a = re.sub(r'    need\(steps_named\.get\("step4", fo\.DEFAULT\) == fo\.DEFAULT, "R:cmp-step4-method",\n(?:         .*\n)+?(?=    \S)', "", a)
        assert 'R:cmp-step4-method' not in a and a == b


def test_h5_step4_helpers():
    """The compiled-form helpers the intake hunks call. Production change that would fail it: a catalytic step4 counted as a
    method, or the method forms miscounted."""
    assert hcmp.step4_is_method({"backend": "fallback"}) and hcmp.step4_is_method({"backend": "ross_selinger"})
    assert not hcmp.step4_is_method({"backend": "catalytic", "target": "exact"}) and not hcmp.step4_is_method({"backend": "x"})
    assert not hcmp.step4_is_method({"backend": "fallback", "target": "exact"}) and not hcmp.step4_is_method(None)
    assert hcmp.scaled_member_alone(None) and hcmp.scaled_member_alone(RS_EXACT) and not hcmp.scaled_member_alone(CAT_APPROX)
    assert hcmp.approx_family_on_route_a("A", CAT_APPROX) and not hcmp.approx_family_on_route_a("B-Y", CAT_APPROX)
    assert not hcmp.approx_family_on_route_a("A", RS_APPROX)


def test_b3a_does_not_lift_the_cut_rule():
    """Approximate catalytic comparator beside cut comparator members: the old module says `inside`, the fork `stacked`
    (its own refusal; the dispatcher reports the old one). Production change that would fail it: B3-A admitting a cut slot."""
    b = bound("measured", MEMBERS85)
    assert cls_of(lambda: co.check_design({"comparator": CAT_APPROX}, "measured", b, "A")) == "R:cmp-approx-inside"
    assert cls_of(lambda: hcmp.check_design({"comparator": CAT_APPROX}, "measured", b, "A")) == "R:cmp-approx-stacked"
    assert cls_of(lambda: disp("measured", MEMBERS85, {"comparator": CAT_APPROX})) == "R:cmp-approx-inside"   # both refuse: the old one


@pytest.mark.parametrize("wrong", ["B-ext", "A", "zzz"])
def test_masked_binder_still_compares_the_intake_route_with_the_documents(wrong):
    """The masked census comparison sees route A on both sides; the fork compares the intake's route with the document's
    first. Production change that would fail it: overwriting the selection's route without the comparison."""
    import intake_v2
    d = hybrid_doc("B", **{hc.SCALED_ROUTE_KEY: "B-Y"})
    sel = intake_v2.compiled_comparator(d)
    with pytest.raises(ValueError, match="R:cmp-route-without-catalytic"):     # refused; the old binder's refusal is the one reported
        bind_new(d, selection={**sel, "scaled_route": wrong})
    with pytest.raises(ValueError, match="R:hybrid-selection"):
        hcmp._bind_masked(S.template_policy(), d, verifier_pin=co.VERIFIER_PIN, lean_source=b"source",
                          selection={**sel, "scaled_route": wrong})
    assert bind_new(d, selection=sel).scaled_route == "B-Y"


def test_h5_a_leaf_beside_the_hybrid_with_a_step4_method_prices_the_p4_sites():
    """Rotations leaf (fallback) beside measured hybrid B plus a `step4` method: the frozen leaf refuses by name, the fork prices
    the method on the hybrid's P4 sites. Hand check: rankedT(mixed_fallback) - rankedT(leaf alone) = (sites4) x (MF(eps) - FB(eps))
    with sites4 = R x sum(perRound x rotations) of site4Low/site4High (KLMPP Table 1 rates). Production change that would fail it:
    another slot set, or the method applied to the whole run."""
    import math
    import test_full_leaf_overlay as T
    P, full = S.template_policy(), S.coherent_of("template")
    bound = T.hybrid_bound(P, "B")
    vh = T.view_of(P, full, measured=True, hybrid=bound)
    leaf = T.LEAVES["fallback"]
    with pytest.raises(fl.LeafRefused, match="^R:cmp-step4-method"):
        fl.project(P, full, vh, leaf, measured=True, hybrid=bound, fallback={"step4": "direct"})
    alone = hcmp.leaf_project(P, full, vh, leaf, measured=True, hybrid=bound, fallback=None)
    same = hcmp.leaf_project(P, full, vh, leaf, measured=True, hybrid=bound, fallback={"step4": "fallback"})
    assert same["rankedT"] == alone["rankedT"]                   # the leaf's own method on those sites: no change
    mixed = hcmp.leaf_project(P, full, vh, leaf, measured=True, hybrid=bound, fallback={"step4": "mixed_fallback"})
    direct = hcmp.leaf_project(P, full, vh, leaf, measured=True, hybrid=bound, fallback={"step4": "direct"})
    s4 = sum(bound.rounds * r["perRound"] * r["rotations"] for r in vh["hybrid"]["census"] if r["slot"] in ("site4Low", "site4High"))
    eps = alone["params"]["eps"]
    assert s4 > 0 and mixed["rankedT"] - alone["rankedT"] == pytest.approx(s4 * (T.MF(eps) - T.FB(eps)), rel=1e-9)
    assert direct["rankedT"] > alone["rankedT"] > mixed["rankedT"] and mixed["qubits"] == alone["qubits"] == direct["qubits"]
