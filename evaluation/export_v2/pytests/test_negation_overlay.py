"""The scratch negation option (`negation_overlay`): `negation := .scratch` priced on the plain, PhaseProduct, PhaseTripleProduct and tree boards.

What this file holds the overlay to, and against what:

* THE COUNTS (fast): `scratch_counts` is `negateResourcesPreSwap` (Lean `ResourceModel.lean`), with its natural-number truncation, checked
  (a) against an independent transliteration written here from the Lean text, edge widths 0..8 and a long range, (b) against the engine's
  own `l2q_full.cost_conventions.negate_resources(w, "legacy")` (the same method as the engine names it), and (c) against the Lean source
  itself when the ForShor checkout is next to this tree (skipped otherwise).
* THE REDUCTION (fast and slow): no `negation` argument adds no key and no argument anywhere, and the price the board returns without it
  is the engine's own view, byte for byte.
* THE ORACLE (slow): the reference implementation of the same rule as an ENGINE change (the engine's own legacy negation counts in the
  symbolic and the integer pricers, `HEADLINE.negate == "legacy"`), applied here at RUN TIME by monkeypatching (nothing on disk changes),
  prices the policy with the ordinary pipeline. The overlay on the UNMODIFIED engine must reproduce that run: T, the engine's second T,
  the gate counts, every level, the scanned-width tier, the PhaseTripleProduct grid-leaf tier, and Q. Q is also checked against two
  independent computations: `scripts/ptp_exact_width.ptp_peak_qubits` (Lean-numeral-checked) and `TreeRun` under the legacy spec.
* THE TREE: a tree whose root is `bands` prices like the band policy; Q equals `2n + TreeRun(legacy).pp`; a tree without negating tables
  is not moved by the option.
* NEGATIVE CONTROLS: every combination the option does not compose with is refused by name, before anything is priced; a mutant of the
  counts is caught by the oracle.
"""
import contextlib
import copy
import functools
import gc
import json
import numbers
import re
import sys
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

HERE = Path(__file__).resolve()
sys.path.insert(0, str(HERE.parents[2]))
sys.path.insert(0, str(HERE.parents[3] / "scripts"))
from export_v2 import canon, engine, epoch, mapping, negation_overlay as no, pp_provider, pricing  # noqa: E402

DATA = HERE.parent / "data" / "negation"
PP_POLICY = DATA / "pp_two_band_negating.policy.json"
PTP_POLICY = DATA / "ptp_negating.policy.json"
DECL = {"method": "scratch", "sourceSha256": "ab" * 32}
DELTA = 0.01


def lean_counts(w):
    """`negateResourcesPreSwap` from the Lean text (ResourceModel.lean:189-285), ℕ subtraction truncating at 0."""
    t = lambda a, b: max(0, a - b)
    a = {"x": t(2 * w, 6), "cnot": t(5 * w, 7), "toffoli": t(2 * w, 3)}
    return {"x": w + a["x"] + 2, "cnot": a["cnot"], "toffoli": a["toffoli"]}


def clear_caches():
    for o in gc.get_objects():
        if isinstance(o, functools._lru_cache_wrapper):
            try:
                o.cache_clear()
            except Exception:
                pass


@pytest.fixture(scope="module")
def eng():
    return engine.load()


@pytest.fixture(scope="module")
def pp_json():
    return json.loads(PP_POLICY.read_text())


@pytest.fixture(scope="module")
def ptp_json():
    return json.loads(PTP_POLICY.read_text())


def policy_of(eng, doc):
    return eng.tables.Policy.from_json(doc).with_widths("exact")


@pytest.fixture(scope="module")
def pp(eng, pp_json):
    return policy_of(eng, pp_json)


@pytest.fixture(scope="module")
def ptp(eng, ptp_json):
    return policy_of(eng, ptp_json)


@contextlib.contextmanager
def legacy_negation_engine(eng, counts=None):
    """The ENGINE change this overlay stands in for, applied at run time: the engine's negation is the legacy (scratch) method, in
    the symbolic pricer (`tcost.negation.negate_counts`) and in the full-run headline model. `counts` overrides the integer counts."""
    import sympy
    import tcost.negation as tn
    import site_engine.fullalg as sfa
    fa = eng.fullalg
    orig_counts, orig_head = tn.negate_counts, sfa.HEADLINE
    integer = counts or (lambda w: fa.cc.negate_resources(int(w), "legacy"))

    def legacy(w):
        if isinstance(w, numbers.Integral):
            return integer(int(w))
        w = sympy.sympify(w)
        return {"x": w + sympy.Max(0, 2 * w - 6) + 2, "cnot": sympy.Max(0, 5 * w - 7), "toffoli": sympy.Max(0, 2 * w - 3)}

    tn.negate_counts = legacy
    sfa.HEADLINE = orig_head.with_(negate="legacy")
    clear_caches()
    try:
        yield
    finally:
        tn.negate_counts, sfa.HEADLINE = orig_counts, orig_head
        clear_caches()


def mismatches(a, b, path="", skip=("scratchNegation",)):
    out = []
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b), key=str):
            if k in skip:
                continue
            if k not in a or k not in b:
                out.append(f"missing {path}/{k}")
            else:
                out += mismatches(a[k], b[k], f"{path}/{k}", skip)
    elif isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            out.append(f"length {path}")
        else:
            for i, (x, y) in enumerate(zip(a, b)):
                out += mismatches(x, y, f"{path}[{i}]", skip)
    elif a != b:
        out.append(f"{path}: {a!r} != {b!r}")
    return out


# the fields that are intentionally NOT the engine-patch run's: a Qualtran peak the overlay does not price, and the rule text
INTENTIONAL = {"/qubits_qualtran_peak", "/qubits_rule"}


def only_intentional(diffs):
    return [d for d in diffs if d.split(":")[0] not in INTENTIONAL]


# =============================================================================================== the counts (fast)
@pytest.mark.parametrize("w", list(range(0, 9)) + [9, 10, 31, 32, 64, 138, 520, 2048])
def test_counts_are_negate_resources_pre_swap_with_truncation(w):
    assert no.scratch_counts(w) == lean_counts(w)
    assert no.scratch_clean_qubits(w) == w + 1


def test_counts_edge_values_are_the_hand_computed_ones():
    # w = 1: complement 1 X + 2; the adder's truncated terms are all 0
    assert no.scratch_counts(1) == {"x": 3, "cnot": 0, "toffoli": 0}
    # w = 3: 2w - 6 = 0 (truncated), 5w - 7 = 8, 2w - 3 = 3
    assert no.scratch_counts(3) == {"x": 5, "cnot": 8, "toffoli": 3}
    # w = 4: 2w - 6 = 2
    assert no.scratch_counts(4) == {"x": 8, "cnot": 13, "toffoli": 5}


def test_counts_agree_with_the_engines_own_legacy_method(eng):
    cc = eng.fullalg.cc
    for w in range(1, 301):
        want = cc.negate_resources(w, "legacy")
        got = no.scratch_counts(w)
        assert (got["x"], got["cnot"], got["toffoli"]) == (want["x"], want["cnot"], want["toffoli"]), w


def test_counts_match_the_lean_source_when_it_is_next_to_this_tree():
    root = HERE.parents[4] / "forshor" / "ForShor" / "ShorVerification" / "Framework" / "Gatecount" / "ResourceModel.lean"
    if not root.exists():
        pytest.skip("the ForShor checkout is not next to this tree")
    text = root.read_text()
    adder = re.search(r"def cuccaroModAddResources \(w : ℕ\) : GateResources where(.*?)cleanAnc", text, re.S).group(1)
    assert re.search(r"x := 2 \* w - 6", adder) and re.search(r"cnot := 5 \* w - 7", adder) and re.search(r"toffoli := 2 \* w - 3", adder)
    neg = re.search(r"def negateResourcesPreSwap \(r : ExtReg\) : GateResources :=(.*?)\n\n", text, re.S).group(1)
    assert "x := w + a.x + 2" in neg and "cnot := a.cnot" in neg and "toffoli := a.toffoli" in neg
    assert "| .scratch => negateResourcesPreSwap" in text


def test_the_delta_of_one_negation_is_the_engines_price_of_both_sides(eng):
    from tcost.bloqs import NegateW
    from export_v2.sliced_add_overlay import _cost
    for w in (1, 5, 9, 138, 520):
        d = dict(no.negate_delta(w))
        old, new = dict(_cost(NegateW(w), "board")), dict(_cost(no._scratch_bloq_class()(w), "board"))
        assert all(d[k] == new[k] - old[k] for k in d)
        r = no.scratch_counts(w)
        assert d["toffoli"] == r["toffoli"] - old["toffoli"]
    # at large widths the scratch method is cheaper in T (its Toffoli count is 2w-3 against 10w..12w)
    assert dict(no.negate_delta(138))["T"] < 0 and dict(no.negate_delta(520))["T"] < 0


# =============================================================================================== the declaration (fast)
def test_the_declaration_form():
    assert no.declared(DECL) == "ab" * 32
    for bad in (None, {}, {"method": "scratch"}, {"method": "oneQubit", "sourceSha256": "ab" * 32},
                {"method": "scratch", "sourceSha256": "AB" * 32}, {"method": "scratch", "sourceSha256": "ab" * 31},
                {"method": "scratch", "sourceSha256": "ab" * 32, "x": 1}, "scratch"):
        with pytest.raises(ValueError, match="^R:negation-form: "):
            no.declared(bad)


def test_method_of_and_binding_are_none_for_the_default():
    for doc in ({}, {"negation": "oneQubit"}, {"mode": "PhaseProduct"}, None, "x", []):
        assert no.method_of(doc) is None
        assert no.binding(doc, "source") is None
    assert no.method_of({"negation": "scratch"}) == "scratch"
    assert no.binding({"negation": "scratch"}, "src") == {"method": "scratch", "sourceSha256": sha256(b"src").hexdigest()}
    with pytest.raises(ValueError, match="^R:negation-form: "):
        no.binding({"negation": "scratch"}, None)
    with pytest.raises(ValueError, match="unknown negation method"):
        no.method_of({"negation": "gidney"})


def test_every_refusal_is_reachable_and_named():
    boom = SimpleNamespace(readout="coherent")
    cases = {
        "R:negation-full": dict(boards=["pp", "full"]),
        "R:negation-readout": dict(readout=True),
        "R:negation-hybrid": dict(hybrid=boom),
        "R:negation-aqft": dict(aqft={"d": 1}),
        "R:negation-primitive": dict(primitive={"p": 1}),
        "R:negation-full-primitive": dict(full_primitive={"p": 1}),
        "R:negation-synthesis": dict(fallback={"global": "x"}),
        "R:negation-design": dict(design={"d": 1}),
        "R:negation-leaf": dict(leaf=object()),
        "R:negation-sliced": dict(sliced={"declaration": "slicedAdd", "sourceSha256": "ab" * 32}),
    }
    for name, kwargs in cases.items():
        assert name in no.REFUSALS
        with pytest.raises(ValueError) as e:
            no.check_request(DECL, **kwargs)
        assert str(e.value).startswith(name + ": ")
    no.check_request(DECL, boards=["pp", "ptp"])         # the boards this module prices
    # the refusals of the other layers (archive, panels, source, form, epoch, lean-peak, unpriced) are tested where they are raised
    assert set(no.REFUSALS) == set(cases) | {"R:negation-lean-peak", "R:negation-form", "R:negation-epoch", "R:negation-panels",
                                             "R:negation-source", "R:negation-unpriced"}


def test_plain_route_is_the_plain_band_route_only():
    doc = {"negation": "scratch"}
    assert no.plain_route(doc)
    assert not no.plain_route({"negation": "oneQubit"}) and not no.plain_route({})
    for flag in ("qualify_readout", "qualify_primitive", "hybrid", "full_primitive", "aqft", "leaf", "sliced", "designed"):
        assert not no.plain_route(doc, **{flag: True}), flag


def test_board_set_drops_the_full_board_only():
    assert no.board_set(["pp", "full", "ptp"]) == ["pp", "ptp"]
    assert no.board_set(["full"]) == []


def test_the_epoch_is_the_live_one_and_the_fingerprint_is_the_module_bytes():
    assert no.EPOCH == "ab1f8887b1b50e56"
    assert canon.epoch_of(epoch.model_of()) == no.EPOCH
    assert no.rule_fingerprint() == sha256(Path(no.__file__).read_bytes()).hexdigest()


# =============================================================================================== the archive key (fast)
def panel(src="ab" * 32, method="scratch"):
    return {"panel": {"scratchNegation": {"method": method, "sourceSha256": src}}}


def test_archive_key_is_derived_from_the_panels_and_checked():
    assert no.archive_negation_of([{"panel": {}}, {"panel": {}}]) is None
    assert no.archive_negation_of([]) is None
    assert no.archive_negation_of([panel(), panel()]) == "scratch"
    with pytest.raises(ValueError, match="^R:negation-panels: "):
        no.archive_negation_of([panel(), {"panel": {}}])
    with pytest.raises(ValueError, match="^R:negation-source: "):
        no.archive_negation_of([panel(), panel("cd" * 32)])
    with pytest.raises(ValueError, match="^R:negation-form: "):
        no.archive_negation_of([panel(method="oneQubit")])
    # the request-level check
    no.check_archive_negation({"archive": {}, "priced": [{"panel": {}}]})
    no.check_archive_negation({"archive": {"negation": "scratch"}, "priced": [panel()]})
    with pytest.raises(ValueError, match="no priced panel"):
        no.check_archive_negation({"archive": {"negation": "scratch"}, "priced": [{"panel": {}}]})
    with pytest.raises(ValueError, match="needs its archive index key"):
        no.check_archive_negation({"archive": {}, "priced": [panel()]})
    with pytest.raises(ValueError, match="not the negation style"):
        no.check_archive_negation({"archive": {"negation": "oneQubit"}, "priced": [panel()]})


def test_the_annotation_sentence_is_added_once_with_one_period():
    for rule in ("The rule.", "The rule"):
        s = no.with_qubits_sentence(rule)
        assert s.count(no.QUBITS_SENTENCE.strip()) == 1 and ".." not in s and s.endswith(".")


# =============================================================================================== defaults (fast)
def test_the_option_is_off_by_default_everywhere():
    import inspect
    from export_v2 import request, tree_view
    for fn in (pricing.price_views, request.build_request, request._build_request, tree_view.pp_view):
        assert inspect.signature(fn).parameters["negation"].default is None, fn.__name__


def test_the_intake_still_refuses_table_json_that_names_scratch():
    """`normalise` (the intake's table JSON route) passes `allow_scratch_negation=False`: the pack's local pricer is not this overlay."""
    src = (HERE.parents[2] / "intake_v2.py").read_text()
    assert "check_table_options(policy_doc, allow_scratch_negation=False)" in src


# =============================================================================================== the boards (slow)
slow = pytest.mark.slow


@slow
def test_reduction_the_board_without_the_option_is_the_engines_own_view(eng, pp, ptp):
    for P, board in ((pp, "pp"), (ptp, "ptp")):
        engine_view = eng.policy_view.view(P, 2048, DELTA, "t")
        got = pricing.price_views(P, "t", "1e-2", [board])[board]
        assert "scratchNegation" not in got
        assert mismatches(engine_view, got, skip=()) == [], board


@slow
def test_pp_board_matches_the_engine_patch_oracle(eng, pp):
    base = eng.policy_view.view(pp, 2048, DELTA, "t")
    mine = copy.deepcopy(base)
    ann = no.adjust_view(pp, mine, DECL)
    with legacy_negation_engine(eng):
        oracle = eng.policy_view.view(pp, 2048, DELTA, "t")
    assert only_intentional(mismatches(mine, oracle)) == []
    assert mine["T"] < base["T"] and mine["qubits"] > base["qubits"] and mine["qubits_qualtran_peak"] is None
    assert oracle["T"] == mine["T"] and oracle["qubits"] == mine["qubits"]
    # the annotation is the saving, per level, and it adds up
    assert ann["deltaT"] == mine["T"] - base["T"]
    assert ann["extraQubits"] == mine["qubits"] - base["qubits"] == mine["qubits"] - ann["oneQubitQubits"]
    assert sum(r["deltaT"] for r in ann["perLevel"]) == pytest.approx(ann["deltaT"])
    assert mine["scratchNegation"]["method"] == "scratch" and mine["scratchNegation"]["sourceSha256"] == DECL["sourceSha256"]


@slow
def test_ptp_board_matches_the_engine_patch_oracle_and_the_lean_checked_peak(eng, ptp, ptp_json):
    import ptp_exact_width as pw
    base = eng.policy_view.view(ptp, 2048, DELTA, "t")
    mine = copy.deepcopy(base)
    no.adjust_view(ptp, mine, DECL)
    with legacy_negation_engine(eng):
        oracle = eng.policy_view.view(ptp, 2048, DELTA, "t")
    assert only_intentional(mismatches(mine, oracle)) == []
    # Q, two more ways: the Lean-numeral-checked formula under each method
    assert base["qubits"] == pw.ptp_peak_qubits(ptp_json, 2048, "exact", "oneQubit")["peak"]
    assert mine["qubits"] == pw.ptp_peak_qubits(ptp_json, 2048, "exact", "scratch")["peak"]
    assert mine["qubits"] - base["qubits"] == 520          # 521 clean qubits at the root level against 1


@slow
def test_the_overlay_is_not_the_oracle_when_the_counts_are_wrong(eng, pp, monkeypatch):
    """Negative control: a mutant of the counts (one more Toffoli per negation) moves the overlay off the oracle."""
    base = eng.policy_view.view(pp, 2048, DELTA, "t")
    good = copy.deepcopy(base)
    no.adjust_view(pp, good, DECL)
    real = no.scratch_counts
    monkeypatch.setattr(no, "scratch_counts", lambda w: {**real(w), "toffoli": real(w)["toffoli"] + 1})
    clear_caches()                  # the engine's own `_cost` and `negate_delta` are memoised per width
    bad = copy.deepcopy(base)
    try:
        no.adjust_view(pp, bad, DECL)
        with legacy_negation_engine(eng):
            oracle = eng.policy_view.view(pp, 2048, DELTA, "t")
        assert only_intentional(mismatches(good, oracle)) == []
        assert only_intentional(mismatches(bad, oracle)) != []
        assert bad["T"] != good["T"]
    finally:
        monkeypatch.undo()
        clear_caches()


@slow
def test_price_views_prices_the_pp_and_ptp_boards_and_refuses_the_rest_first(eng, pp, ptp):
    got = pricing.price_views(pp, "t", "1e-2", ["pp"], negation=DECL)
    oracle = copy.deepcopy(eng.policy_view.view(pp, 2048, DELTA, "t"))
    no.adjust_view(pp, oracle, DECL)
    assert mismatches(oracle, got["pp"], skip=()) == []

    def pricer(*a, **k):
        raise AssertionError("priced a refused request")

    for name, boards, kwargs in (("R:negation-full", ["pp", "full"], {}), ("R:negation-full", ["full"], {}),
                                 ("R:negation-readout", ["pp"], dict(measured=True)),
                                 ("R:negation-hybrid", ["pp"], dict(hybrid=SimpleNamespace(readout="coherent"))),
                                 ("R:negation-aqft", ["pp"], dict(aqft={"d": 1})),
                                 ("R:negation-primitive", ["pp"], dict(primitive={"p": 1})),
                                 ("R:negation-full-primitive", ["pp"], dict(full_primitive={"p": 1})),
                                 ("R:negation-synthesis", ["pp"], dict(fallback={"global": "x"})),
                                 ("R:negation-leaf", ["pp"], dict(leaf=object())),
                                 ("R:negation-sliced", ["pp"], dict(sliced={"declaration": "slicedAdd", "sourceSha256": "ab" * 32}))):
        with pytest.raises(ValueError, match="^" + re.escape(name)):
            pricing.price_views(pp, "t", "1e-2", boards, negation=DECL, pricer=pricer, **kwargs)
    with pytest.raises(ValueError, match="^R:negation-form"):
        pricing.price_views(pp, "t", "1e-2", ["pp"], negation={"method": "scratch"}, pricer=pricer)
    ptp_view = pricing.price_views(ptp, "t", "1e-2", ["ptp"], negation=DECL)["ptp"]
    assert ptp_view["scratchNegation"]["method"] == "scratch" and ptp_view["qubits_qualtran_peak"] is None


def test_mapping_refuses_a_scratch_panel_on_the_full_board_and_with_a_lean_labelled_peak():
    with pytest.raises(ValueError, match="^R:negation-full"):
        mapping.panel_of({"qubits_label": "", "qubits_rule": "", "scratchNegation": {}}, epoch="e", row_id="r", board="full",
                         delta="1e-2", verification={})
    with pytest.raises(ValueError, match="^R:negation-lean-peak"):
        mapping.panel_of({"qubits_label": "", "qubits_rule": "", "scratchNegation": {}}, epoch="e", row_id="r", board="pp",
                         delta="1e-2", verification={}, lean_peak={"n": 1})


# =============================================================================================== the tree (slow)
@pytest.fixture(scope="module")
def starter():
    from tree_route import starter as s
    return s


def tree_priced(raw, negation):
    from export_v2 import tree_view
    return tree_view.pp_view(raw, 2048, DELTA, "t", negation=negation)


@slow
def test_a_tree_of_bands_prices_like_the_band_policy_and_q_is_the_legacy_tree_run(eng, starter):
    from export_v2 import tree_overlay
    raw = starter.EXAMPLES["bands"]()
    scratch = dict(raw, scratch_negation=True)
    one, sc = tree_priced(raw, None), tree_priced(scratch, DECL)
    P = tree_overlay.policy_of(raw)
    band = eng.policy_view.view(P, 2048, DELTA, "t")
    no.adjust_view(P, band, DECL)
    assert sc["T"] == band["T"] and sc["qubits"] == band["qubits"] and sc["agree"] and sc["T"] < one["T"] and sc["qubits"] > one["qubits"]
    run = tree_overlay.run_of(scratch)
    assert run.impl == "legacy" and sc["qubits"] == 2 * 2048 + run.pp(2048, 2048)


@slow
@pytest.mark.parametrize("name", ["mixed", "karatsuba-root", "toom3-root"])
def test_trees_with_negating_tables_get_cheaper_in_t_and_wider_and_q_is_the_legacy_run(eng, starter, name):
    from export_v2 import tree_overlay
    raw = starter.EXAMPLES[name]()
    scratch = dict(raw, scratch_negation=True)
    one, sc = tree_priced(raw, None), tree_priced(scratch, DECL)
    assert sc["T"] < one["T"] and sc["qubits"] > one["qubits"] and sc["agree"] and sc["engine2_T"] == sc["T"]
    run = tree_overlay.run_of(scratch)
    assert sc["qubits"] == 2 * 2048 + run.pp(2048, 2048)
    assert sc["scratchNegation"]["method"] == "scratch"


@slow
def test_a_tree_without_a_negating_table_is_not_moved_by_the_option(starter):
    raw = starter.EXAMPLES["leaf"]()
    one, sc = tree_priced(raw, None), tree_priced(dict(raw, scratch_negation=True), DECL)
    assert (sc["T"], sc["qubits"]) == (one["T"], one["qubits"])


@slow
def test_tree_negative_controls(starter):
    from export_v2 import tree_overlay, tree_view
    raw = starter.EXAMPLES["mixed"]()
    with pytest.raises(ValueError, match="^R:negation-unpriced"):          # the tree names the method, the request does not
        tree_priced(dict(raw, scratch_negation=True), None)
    with pytest.raises(ValueError, match="^R:negation-unpriced"):          # the request names the method, the tree does not
        tree_priced(raw, DECL)
    with pytest.raises(ValueError, match="^R:negation-full"):              # the full board stays refused
        tree_overlay.price_full(dict(raw, scratch_negation=True), ["1e-2"])
    with pytest.raises(ValueError, match="^R:negation-form"):
        tree_priced(dict(raw, scratch_negation=True), {"method": "scratch"})


# =============================================================================================== the option matrix (fast)
# PREDICTED before the run, from the rule alone: the scratch negation is priced on the single-product boards (pp, ptp, and the tree's
# pp board) with no other option beside it; everything else is refused by name, and the refusal is raised before anything is priced.
OPTION_KWARGS = {
    "none": {},
    "readout": dict(measured=True),
    "hybrid": dict(hybrid=SimpleNamespace(readout="coherent")),
    "aqft": dict(aqft={"d": 1}),
    "primitive": dict(primitive={"p": 1}),
    "full_primitive": dict(full_primitive={"p": 1}),
    "fallback": dict(fallback={"global": "x"}),
    "leaf": dict(leaf=object()),
    "sliced": dict(sliced={"declaration": "slicedAdd", "sourceSha256": "ab" * 32}),
}
PREDICTED = {("none", ("pp",)): None, ("none", ("ptp",)): None, ("none", ("pp", "ptp")): None,
             ("none", ("full",)): "R:negation-full", ("none", ("pp", "full")): "R:negation-full",
             **{(opt, boards): {"readout": "R:negation-readout", "hybrid": "R:negation-hybrid", "aqft": "R:negation-aqft",
                                "primitive": "R:negation-primitive", "full_primitive": "R:negation-full-primitive",
                                "fallback": "R:negation-synthesis", "leaf": "R:negation-leaf", "sliced": "R:negation-sliced"}[opt]
                for opt in OPTION_KWARGS if opt != "none" for boards in (("pp",), ("ptp",))}}


@pytest.mark.parametrize("key", sorted(PREDICTED, key=str))
def test_option_matrix_matches_the_prediction_and_refuses_before_pricing(key, monkeypatch):
    opt, boards = key[0], list(key[1])
    want = PREDICTED[key]
    kwargs = OPTION_KWARGS[opt]
    check_kwargs = dict(boards=boards, readout=kwargs.get("measured", False), hybrid=kwargs.get("hybrid"), aqft=kwargs.get("aqft"),
                        primitive=kwargs.get("primitive"), full_primitive=kwargs.get("full_primitive"), fallback=kwargs.get("fallback"),
                        leaf=kwargs.get("leaf"), sliced=kwargs.get("sliced"))
    if want is None:
        no.check_request(DECL, **check_kwargs)
        return

    def pricer(*a, **k):
        raise AssertionError("priced a refused request")
    with pytest.raises(ValueError) as e:
        pricing.price_views(SimpleNamespace(with_widths=lambda w: object()), "t", "1e-2", boards, negation=DECL, pricer=pricer, **kwargs)
    assert str(e.value).startswith(want + ": "), (key, str(e.value)[:100])


# =============================================================================================== the request (slow)
@slow
def test_a_request_under_the_option_prices_every_delta_on_the_pp_board_and_carries_the_archive_key(tmp_path, pp_json):
    from export_v2 import evidence, request
    from test_evidence import make_tree
    model = epoch.model_of()
    ev = tmp_path / "ev"
    evidence.run_mirror(pp_json, "pp", make_tree(tmp_path / "t", pin=model["forshor"]["pin"], lean=model["lean"]), ev)
    args = dict(model=model, store=evidence.EvidenceStore(ev), head_sha="a" * 40, pull_number=77, github_login="fixture-user",
                run_id="7700", submitted_at="2026-11-05T17:00:00Z", evaluated_at="2026-11-05T18:00:00Z", archive_commit="b" * 40,
                accepted_ids=["a" * 40], evaluation_key="e" * 64, base_generation="1", number=1)
    plain = request.build_request(pp_json, **args)
    assert "negation" not in plain["archive"] and not no.blocks(plain["priced"])
    got = request.build_request(pp_json, negation=DECL, **args)
    assert got["archive"]["negation"] == "scratch"
    assert [p["board"] for p in got["priced"]] == ["pp"] * len(got["priced"]) and got["priced"]
    assert len(got["priced"]) == len([p for p in plain["priced"] if p["board"] == "pp"])
    assert all(b == {**b, "method": "scratch", "sourceSha256": DECL["sourceSha256"]} for b in no.blocks(got["priced"]))
    for g in got["priced"]:
        p = next(q for q in plain["priced"] if (q["board"], q["delta"]) == (g["board"], g["delta"]))
        assert g["panel"]["T"] < p["panel"]["T"] and g["row"]["T"] == g["panel"]["T"]
    no.check_archive_negation(got)
    # negative controls on the whole request
    bad = copy.deepcopy(got)
    bad["archive"].pop("negation")
    with pytest.raises(ValueError, match="needs its archive index key"):
        no.check_archive_negation(bad)
    bad = copy.deepcopy(plain)
    bad["archive"]["negation"] = "scratch"
    with pytest.raises(ValueError, match="no priced panel"):
        no.check_archive_negation(bad)


class _NoStore:
    """A store that fails the test if a refused request gets as far as the evidence lookup."""
    def stomirror(self, *a, **k):
        raise AssertionError("a refused scratch request reached the evidence store")


def _request_args():
    return dict(model=epoch.model_of(), store=_NoStore(), head_sha="a" * 40, pull_number=77, github_login="fixture-user",
                run_id="7700", submitted_at="2026-11-05T17:00:00Z", evaluated_at="2026-11-05T18:00:00Z", archive_commit="b" * 40,
                accepted_ids=["a" * 40], evaluation_key="e" * 64, base_generation="1", number=1)


@slow
@pytest.mark.parametrize("asked", [["pp", "full"], ["full"], ["full", "pp"]])
def test_a_scratch_request_that_names_the_full_board_is_refused_by_name_not_narrowed(pp_json, asked):
    """I1 (owner ruling 7a): the full order-finding board beside the scratch negation is refused by R:negation-full on the request route,
    before any evidence is read and before anything is priced; it is never dropped from the board set."""
    from export_v2 import request
    with pytest.raises(ValueError, match="^R:negation-full: "):
        request.build_request(pp_json, negation=DECL, boards=asked, **_request_args())


@slow
def test_a_scratch_request_for_a_full_only_variant_is_refused_by_name(pp_json):
    from export_v2 import request
    with pytest.raises(ValueError, match="^R:negation-full: "):
        request.build_request(pp_json, negation=DECL, primitive_from="c" * 40,
                              **dict(_request_args(), accepted_ids=["a" * 40, "c" * 40]))


@slow
def test_a_board_set_is_for_the_scratch_negation_only_and_must_be_the_one_board(pp_json, ptp_json):
    from export_v2 import request
    with pytest.raises(ValueError, match="scratch negation only"):
        request.build_request(pp_json, boards=["pp"], **_request_args())
    with pytest.raises(ValueError, match="pp board alone"):             # the other single-product board is not this policy's
        request.build_request(pp_json, negation=DECL, boards=["ptp"], **_request_args())
    with pytest.raises(ValueError, match="ptp board alone"):
        request.build_request(ptp_json, negation=DECL, boards=["pp"], **_request_args())


@slow
def test_the_default_board_set_of_a_scratch_request_is_the_single_product_board_alone(pp_json, ptp_json):
    """Without a named board set the request is the one-board (PhaseProduct-only or PhaseTripleProduct-only) submission the site admits."""
    from export_v2 import request
    class Reached(Exception):
        pass
    class Store:
        def stomirror(self, policy_json, model, board):
            raise Reached(board)
    args = dict(_request_args(), store=Store())
    for doc, board in ((pp_json, "pp"), (ptp_json, "ptp")):
        with pytest.raises(Reached) as e:
            request.build_request(doc, negation=DECL, **args)
        assert e.value.args == (board,)


@slow
def test_a_scratch_tree_panel_keeps_the_band_label_for_q_not_the_kernel_one(starter):
    """The tree's kernel-checked Q label belongs to the circuit Lean's tree module states; a scratch tree's Q is a formula, labelled as a band policy's is."""
    from export_v2 import tree_view
    raw = starter.EXAMPLES["mixed"]()
    one = tree_view.tree_panel(tree_priced(raw, None), raw, board="pp", epoch="e", row_id="r" * 40, delta="1e-2", verification={})
    scratch_raw = dict(raw, scratch_negation=True)
    view = tree_priced(scratch_raw, DECL)
    sc = tree_view.tree_panel(view, scratch_raw, board="pp", epoch="e", row_id="r" * 40, delta="1e-2", verification={})
    assert one["qubitsLabel"] == tree_view.PP_QUBITS_LABEL and "kernel" in one["qubitsLabel"]
    assert sc["qubitsLabel"] == view["qubits_label_band"] and "kernel" not in sc["qubitsLabel"]
    assert "kernel proves" not in sc["qubitsRule"] and no.QUBITS_SENTENCE.strip() in sc["qubitsRule"]
    assert sc["scratchNegation"]["method"] == "scratch"
