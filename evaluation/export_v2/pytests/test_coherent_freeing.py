"""The coherent reference run, freed (rows G1, G2, G3): catalytic steps beside the QFT families, synthesis methods on the
reference run and on the exponent IQFT, and a PhaseProduct leaf beside those methods.

THE ORACLE comes first: with no catalytic step `coherent_design_overlay.project` must reproduce `qft_overlay.project`
exactly (the four corners of `test_exponent_coherent.py` and the family combinations), so every design the old path
already priced is untouched. Then each new price is checked against something that is not the code under test:

  G1  the designs priced for the site's fixture by an independent route (`coherent-design-steps.json.gz`: the three
      designs, pinned here by the sha256 of each `fullRun.qft` block), and the qubit and error ledgers re-added by hand;
  G2  the method law by hand from the frozen census (the global method reaches every rotation; the exponent site is the
      census part "final QFT on the exponent register"; `rest` includes the IQFT unless the exponent is named);
  G3  the reduction (naming a leaf site with the leaf's own method changes nothing) and the three-way agreement of the
      rotations leaf, `fallback_overlay` and `coherent_synthesis` on the same census.

Each test names the production change that would fail it.

    PYTHONPATH=. python -m pytest export_v2/pytests/test_coherent_freeing.py -q --runslow      (from evaluation/)
"""
import hashlib
import json
import math
from fractions import Fraction
from pathlib import Path

import pytest

import _hybrid_support as S
from export_v2 import (canon, coherent_design_overlay as cd, coherent_leaf_overlay as cl, coherent_synthesis as cs,
                       engine, epoch as epoch_module, fallback_overlay as fo, full_leaf_overlay as fl, mapping,
                       phase_overlay, pricing, qft_overlay, readout_qft_overlay)

pytestmark = pytest.mark.slow
DATA = Path(__file__).parent / "data"
STEPS = ("step1", "step2", "step4", "step5")
CAT = {"backend": "catalytic", "target": "approximate", "max_error": "25e-5"}
CAT_EXACT = {"backend": "catalytic", "target": "exact"}
RS_APPROX = {"backend": "ross_selinger", "target": "approximate", "max_error": "25e-5"}
CORNERS = {"rs-exact": {"backend": "ross_selinger", "target": "exact"}, "rs-approx": RS_APPROX, "cat-exact": CAT_EXACT,
           "cat-approx": CAT}
FB = lambda eps: 1.03 * math.log2(1 / (2 * eps)) + 5.75      # noqa: E731  KLMPP Table 1, fair.fb_site_t
POOL = Fraction(1, 200)
LEAF = {"schema": fl.LEAF_SCHEMA, "form": "rotations", "method": "fallback"}
CMA = {"schema": fl.LEAF_SCHEMA, "form": "cma", "max_error": "25e-5"}


def step(max_error="1e-3"):
    return {"backend": "catalytic", "max_error": max_error}


#: sha256 of the canonical JSON of `fullRun.qft` for the three designs of the site's fixture
#: (`contracts/fixtures/v2/extract_coherent_design_steps.py`, priced on the committed real policy 1bc92ac6e1e82ba3).
FIXTURE = {
    "steps-only": ({}, {s: step() for s in STEPS}, "cd49738d10815fdaad16039c73eec3b232c178173df037220f5cb417198a5d94"),
    "families-and-steps": ({f: CAT for f in ("data", "work", "scratch")}, {s: step() for s in STEPS},
                           "be6ef7ba9d3cbee7bbc7ff7844ccb9ab9e4e86f6037c3712fc34ab59a1047aa8"),
    "exponent-and-steps": ({"exponent": CAT}, {s: step() for s in STEPS},
                           "fe3b6795fb55d094119e48bca81d8cbaf7a0504ce90918e227cf37ba9f395226"),
}


@pytest.fixture(scope="module")
def tpl():
    return S.template_policy(), S.coherent_of("template")


def design_of(qft, phase):
    body = {"schema": "forshor.design-local/v1", "qft": qft}
    if phase:
        body["phase_product"] = phase
    from export_v2 import full_run_design
    return full_run_design.design_of({"schema": "forshor.full-run-selection/v1", "design": body})


def view_of(P, full, *, design=None, fallback=None, leaf=None):
    v = {k: full.get(k) for k in pricing.FULL_KEYS}
    pricing.full_hooks(P, full, v, mapping.DESIGN_DELTA, design=design, fallback=fallback, leaf=leaf)
    return v


def refused(fn, cls):
    with pytest.raises(ValueError) as caught:
        fn()
    assert cls in str(caught.value), str(caught.value)[:200]


# ============================================================================ G1: steps beside families
@pytest.mark.parametrize("corner", list(CORNERS))
def test_oracle_the_exponent_corners_are_qft_overlays_own(tpl, corner):
    """With no catalytic step the module's price is `qft_overlay.project`'s, key for key: the four corners of the exponent
    family. Production change that would fail this: any drift of the module from the donor's census, ledger or qubit
    accounting (it would move every design the old path priced)."""
    P, full = tpl
    design = {"exponent": CORNERS[corner]}
    assert cd.project(P, full, design) == qft_overlay.project(P, full, design)


@pytest.mark.parametrize("design", [{"data": CAT}, {"data": CAT, "work": CAT, "scratch": CAT},
                                    {"data": CAT, "exponent": CAT_EXACT}, {"work": RS_APPROX, "exponent": RS_APPROX}])
def test_oracle_family_combinations_are_qft_overlays_own(tpl, design):
    """The same oracle on family combinations (incl. the exponent beside others, which `qft_overlay` prices already).
    Production change that would fail this: the module treating a combination differently from the donor."""
    P, full = tpl
    assert cd.project(P, full, design) == qft_overlay.project(P, full, design)


def test_dispatch_is_only_on_the_refused_shape(tpl):
    """`applies` is true only for a design that names a catalytic step; `full_hooks` then leaves every step-free design to
    `qft_overlay.project` (negative control: the hunk is not reached by a design-only panel). Production change that would
    fail this: a dispatcher that sends step-free designs to the new module, or one that never does for a step design."""
    P, full = tpl
    assert not cd.applies(None) and not cd.applies({}) and not cd.applies({"data": CAT})
    assert cd.applies({"step1": step()}) and cd.applies({"data": CAT, "step5": step()})
    plain = view_of(P, full, design={"data": CAT})
    assert plain["qft"] == qft_overlay.project(P, full, {"data": CAT})
    stepped = view_of(P, full, design={"step1": step()})
    assert "phaseSteps" in stepped["qft"] and "phaseSteps" not in plain["qft"]


@pytest.mark.parametrize("name", list(FIXTURE))
def test_the_site_fixture_designs_are_reproduced_by_the_full_dispatch(name):
    """The three designs the site team priced through an independent in-process swap (`extract_coherent_design_steps.py`)
    equal what `pricing.price_views` now publishes under `fullRun.qft`, byte for byte (the block's canonical sha256).
    Production change that would fail this: any change to the step census patch, the allowance split, the gradient width or
    the qubit accounting of the coherent route."""
    qft, phase, digest = FIXTURE[name]
    policy = engine.load().tables.Policy.from_json(json.loads((DATA / "real" / "1bc92ac6e1e82ba3.policy.json").read_text()))
    model = epoch_module.model_of()
    mirror = {"harness": "check_banded_policy", "widths": "exact", "verdict": "accepted", "recordSha256": "b" * 64,
              "claim": "policy-algebra-and-exact-widths",
              "ran": {"lean": model["lean"], "stoCommit": model["sto"]["commit"], "forshorPin": model["forshor"]["pin"]}}
    views = pricing.price_views(policy, "Submission aaaaaaaaaaaa", mapping.DESIGN_DELTA, ["pp", "full"],
                                design=design_of(qft, phase))
    panel = mapping.panel_of(views["full"], epoch=canon.epoch_of(model), row_id="a" * 40, board="full",
                             delta=mapping.DESIGN_DELTA, verification={"stoMirror": mirror, "forshorPolicy": None})
    block = json.loads(json.dumps(panel["fullRun"]["qft"]))
    assert hashlib.sha256(json.dumps(block, sort_keys=True, separators=(",", ":")).encode()).hexdigest() == digest


def test_the_ledgers_close_and_the_qubits_add_up(tpl):
    """Families and all four steps: the error ledger re-added from its entries is inside the pool, the allowance claims are
    the pool's `allowances` figure, and the peak is the frozen run's peak plus the catalyst and the workspace the block
    names. Production change that would fail this: a claim dropped from the ledger, a catalyst register not added, or the
    exponent register's live width lost from the peak."""
    P, full = tpl
    design = design_of({f: CAT for f in ("data", "work", "scratch")}, {s: step() for s in STEPS})
    b = cd.project(P, full, design)
    ledger = b["budget"]["ledger"]
    assert Fraction(sum(Fraction(v).limit_denominator(10**9) for v in ledger.values())) <= POOL + Fraction(1, 10**9)
    assert b["qubitsPeak"] == int(full["qubits_peak"]) + b["catalystQubits"] + b["workspaceQubits"] == b["qubits"]
    assert b["phaseSteps"]["steps"].keys() == set(STEPS)
    assert b["T"] < full["T"]


def test_the_exponent_family_beside_steps_keeps_its_register(tpl):
    """The exponent register is held all run: a design with the exponent family and a step prices at most the base's peak
    plus catalyst, never below the reference peak. Production change that would fail this: a step design that drops the
    held register's qubits from the coherent peak."""
    P, full = tpl
    b = cd.project(P, full, design_of({"exponent": CAT}, {"step1": step()}))
    assert b["qubitsPeak"] >= int(full["qubits_peak"])


def test_a_malformed_or_default_step_is_refused_or_free(tpl):
    """A step without its `max_error` is refused by name; the default route (a Ross-Selinger step) is omission and prices
    as the step-free design. Production change that would fail this: a step silently priced with a default allowance."""
    P, full = tpl
    refused(lambda: cd.project(P, full, {"step1": {"backend": "catalytic"}}), "max_error")
    refused(lambda: cd.project(P, full, {"step1": {"backend": "ross_selinger", "target": "exact"}}), "step")


def test_the_semiclassical_side_keeps_its_exponent_refusal():
    """RULE: beside the measured readout the exponent family stays refused (`R:exponent-measured`) and its rotation
    backend stays refused by the base split. Production change that would fail this: lifting either on the measured route."""
    exp = {"schema": "forshor.full-run-selection/v1",
           "design": {"schema": "forshor.design-local/v1", "qft": {"exponent": CAT_EXACT}}}
    refused(lambda: readout_qft_overlay.design_of_measured(exp), "exponent")
    sel = {"schema": "forshor.full-run-selection/v1",
           "design": {"schema": "forshor.design-local/v1", "qft": {"exponent": {"rotation_backend": "fallback"}}}}
    refused(lambda: fo.split_rotations(sel), "R:fallback-exponent")
    stripped, rotations = cs.split_rotations(sel)
    assert rotations == {"exponent": "fallback"}


# ============================================================================ G2: methods on the coherent run
def test_the_global_method_reaches_every_rotation_incl_the_exponent_iqft(tpl):
    """A global fallback on the plain coherent run re-prices all R rotations at the run's own eps: T = T + R (law - rate),
    by hand. Production change that would fail this: a global method that stops short of the exponent IQFT, or a second
    pool division."""
    P, full = tpl
    v = view_of(P, full)
    expected, synthesis = cs.priced_of(P, full, v, {"global": "fallback"})
    R = int(full["rotations"])
    hand = full["T"] + R * (FB(full["eps"]) - full["T_per_rotation"])
    assert expected["T"] == pytest.approx(hand, rel=1e-12)
    assert synthesis["route"] == "reference-coherent" and synthesis["design"]["global"] == "fallback"


@pytest.mark.parametrize("fallback", [{"global": "fallback"}, {"exponent": "fallback"}, {"data": "fallback", "global": "mixed_fallback"}])
def test_the_expected_block_starts_from_the_peak_the_publisher_ranks(tpl, fallback):
    """RC02 (S3-fix): the base of a method on the plain coherent run is the live peak the PUBLISHED panel ranks (`full_run_of`'s `qubits` is
    `qubits_peak`), not the engine view's static layout total. `mapping.ranked_price_of` of the published full run re-derives the deterministic
    price and `expected_t.check` refuses a block whose `baseQubits` is not that number (it was 43904 against 13302, a raw ValueError at
    publication). Production change that would fail this: taking `view["qubits"]` (the layout) as the base of the coherent route."""
    P, full = tpl
    v = view_of(P, full, fallback=fallback)
    published = {"T": full["T"], "qubits": full["qubits_peak"], "expected": v["expected"], "synthesis": v["synthesis"]}   # what `full_run_of` shows
    assert v["expected"]["baseQubits"] == int(full["qubits_peak"]) != int(full["qubits"])
    ranked = mapping.ranked_price_of(published)          # raised "does not add up from the deterministic price it starts from"
    assert ranked["T"] == v["expected"]["T"] and ranked["qubits"] == v["expected"]["qubits"]


def test_the_exponent_site_is_the_census_part_and_nothing_else(tpl):
    """`exponentRotations`: the site is the part "final QFT on the exponent register" of the frozen census, and the change in
    T is exactly its rotations times (law - Ross-Selinger rate). Production change that would fail this: a site that
    counts another part, or one that re-prices rotations outside the named site."""
    P, full = tpl
    part = next(p for p in full["parts"] if p["part"] == "final QFT on the exponent register")
    v = view_of(P, full)
    expected, synthesis = cs.priced_of(P, full, v, {"exponent": "fallback"})
    n = int(part["rotations"])
    assert synthesis["sites"]["exponent"]["rotations"] == n
    rs = synthesis["tPerRotationRossSelinger"]
    assert full["T"] - expected["T"] == pytest.approx(n * (rs - FB(full["eps"])), rel=1e-9)
    assert [t["scope"] for t in expected["terms"]] == [cs.EXPONENT_SCOPE]


def test_rest_includes_the_iqft_unless_the_exponent_is_named(tpl):
    """A global method beside a named data family: `rest` is the run's rotations minus the named site, so the exponent
    IQFT is in `rest`; naming the exponent as well takes it out of `rest` and leaves the total the same when the methods
    agree. Production change that would fail this: `rest` computed without the IQFT, or double-counting a named site."""
    P, full = tpl
    v = view_of(P, full)
    _e1, s1 = cs.priced_of(P, full, v, {"global": "fallback", "data": "fallback"})
    _e2, s2 = cs.priced_of(P, full, v, {"global": "fallback", "data": "fallback", "exponent": "fallback"})
    exp = int(next(p for p in full["parts"] if p["part"] == "final QFT on the exponent register")["rotations"])
    assert s1["sites"]["rest"]["rotations"] - s2["sites"]["rest"]["rotations"] == exp
    assert sum(c["rotations"] for c in s1["sites"].values()) == sum(c["rotations"] for c in s2["sites"].values()) \
        == int(full["rotations"])
    assert _e1["T"] == pytest.approx(_e2["T"], rel=1e-12)


def test_a_method_beside_a_family_design_prices_on_the_design_block(tpl):
    """Methods beside a coherent design price on `fullRun.qft` as the base: one division of the design's synthesis budget
    over the base's rotations. Production change that would fail this: a method that prices on the plain census
    (dropping the design's catalytic family), or a pool division other than the base block's."""
    P, full = tpl
    design = {"data": CAT}
    v = view_of(P, full, design=design)
    q = v["qft"]
    expected, synthesis = cs.priced_of(P, full, v, {"work": "fallback"})
    eps = Fraction(q["budget"]["synthesisBudget"]) / q["rotations"]
    assert synthesis["eps"] == pytest.approx(float(eps), rel=1e-12)
    work = synthesis["sites"]["work"]["rotations"]
    assert expected["T"] == pytest.approx(q["T"] + work * (FB(float(eps)) - synthesis["tPerRotationRossSelinger"]), rel=1e-9)
    assert expected["qubits"] >= q["qubits"]


def test_the_catalytic_exponent_family_has_no_rotation_to_synthesise(tpl):
    """A catalytic exponent family beside an exponent method is refused by name (its kept phases are exact additions);
    a catalytic step beside a method is not priced together. Production change that would fail this: pricing a method on
    a site the design removed, or a ledger holding a step and a method of one site."""
    sel = {"schema": "forshor.full-run-selection/v1",
           "design": {"schema": "forshor.design-local/v1", "qft": {"exponent": {**CAT_EXACT, "rotation_backend": "fallback"}}}}
    refused(lambda: cs.split_rotations(sel), "R:fallback-catalytic")
    P, full = tpl
    v = view_of(P, full, design={"step1": step()})
    refused(lambda: cs.priced_of(P, full, v, {"step1": "fallback"}), "R:fallback-catalytic-step")


def test_a_catalytic_step_beside_a_method_on_any_site_is_refused(tpl):
    """Lean's `FullRunDesign.body?` has no body for a catalytic step together with a method, so the pricer refuses a method
    on ANY site (another step, a family, the exponent, the global one) beside a step, not only one naming the step itself.
    Production change that would fail this: a check that looks only at the step's own site (the global method would
    re-price the catalyst preparation). Control: the same methods without the step price."""
    P, full = tpl
    v = view_of(P, full, design={"step1": step()})
    for methods in ({"step2": "fallback"}, {"work": "fallback"}, {"exponent": "fallback"}, {"global": "fallback"}):
        refused(lambda m=methods: cs.priced_of(P, full, v, m), "R:fallback-catalytic-step")
    assert cs.priced_of(P, full, view_of(P, full, design={"data": CAT}), {"exponent": "fallback"})[0]["T"] > 0


def test_the_duplicate_key_tells_an_exponent_only_method_from_the_plain_run():
    """An exponent-only method is a design of its own (its key names the exponent), a global method with the same method
    on the exponent is the global design, and the unnamed design has no key. Production change that would fail this: the
    key of an exponent-only method being None (it would share the plain run's archive and repeat rule)."""
    assert cs.duplicate_key({}) is None and cs.duplicate_key(None) is None
    only = cs.duplicate_key({"exponent": "fallback"})
    assert only is not None and only["exponent"] == "fallback" and only["rest"] == "ross_selinger"
    assert cs.duplicate_key({"exponent": "fallback"}, hybrid=True)["exponent"] == "fallback"
    assert cs.duplicate_key({"exponent": "fallback", "global": "fallback"}) == cs.duplicate_key({"global": "fallback"})
    assert cs.duplicate_key({"exponent": "ross_selinger"}) is None
    assert cs.duplicate_key({"exponent": "fallback"}) != cs.duplicate_key({"exponent": "mixed_fallback"})


def test_pricing_dispatch_leaves_the_semiclassical_and_leafless_routes_alone(tpl):
    """A method on the measured route is still `fallback_overlay`'s (an exponent method there stays refused); the coherent
    hunk is reached only without a readout and without a leaf. Production change that would fail this: a dispatcher that
    takes the measured route, or one that skips the leaf."""
    P, full = tpl
    v = {k: full.get(k) for k in pricing.FULL_KEYS}
    refused(lambda: pricing.full_hooks(P, full, v, mapping.DESIGN_DELTA, measured=True, fallback={"exponent": "fallback"}),
            "R:fallback")
    refused(lambda: pricing.full_hooks(P, full, {k: full.get(k) for k in pricing.FULL_KEYS}, "1e-3",
                                       fallback={"data": "fallback"}), "delta")


# ============================================================================ G3: a leaf beside the methods
def test_naming_a_leaf_site_with_the_leafs_own_method_changes_nothing(tpl):
    """THE REDUCTION: on the coherent run with a design, naming `work`, `scratch` and Step 1 with the leaf's own method
    reproduces the leaf alone, in T and in qubits (the sites leave the leaf's class but not the price). Production change
    that would fail this: the route guard lifted for more than the method (a partition or ledger change), or a named
    site priced at another eps than a leaf site."""
    P, full = tpl
    design = {"data": CAT}
    alone = view_of(P, full, design=design, leaf=LEAF)["leaf"]
    for named in ({"work": "fallback"}, {"work": "fallback", "scratch": "fallback", "step1": "fallback"}):
        got = view_of(P, full, design=design, fallback=named, leaf=LEAF)["leaf"]
        assert got["rankedT"] == alone["rankedT"] and got["qubits"] == alone["qubits"]
        assert set(got["sites"]) == set(alone["sites"]) - {f"qft_{k}" if k in ("work", "scratch") else k for k in named}


def test_a_method_beside_the_leaf_moves_only_its_site(tpl):
    """A different method on one site moves T by that site's rotations times the two laws' difference and nothing else.
    Production change that would fail this: a named site re-pricing other sites, or the leaf reaching the named one."""
    P, full = tpl
    design = {"data": CAT}
    alone = view_of(P, full, design=design, leaf=LEAF)
    got = view_of(P, full, design=design, fallback={"work": "mixed_fallback"}, leaf=LEAF)["leaf"]
    MF = lambda eps: 0.53 * math.log2(1 / (2 * eps)) + 4.86      # noqa: E731
    n = got["params"]["terms"]
    work = next(t for t in n if t["scope"] == "qft:work")
    eps = got["params"]["eps"]
    assert work["method"] == "rotation-mixed-fallback"
    assert got["rankedT"] - alone["leaf"]["rankedT"] == pytest.approx(work["sites"] * (MF(eps) - FB(eps)), rel=1e-6)


def test_the_exponent_family_is_not_double_counted_beside_the_leaf(tpl):
    """A catalytic exponent family removes the native exponent leaf site; the partition of the base's rotations holds on
    both routes. Production change that would fail this: the exponent IQFT left as a leaf site beside a design that
    removed it (or counted twice)."""
    P, full = tpl
    v = view_of(P, full, design={"exponent": CAT}, leaf=LEAF)
    leaf, q = v["leaf"], v["qft"]
    assert "qft_exponent" not in leaf["sites"]
    assert sum(s["sites"] for s in leaf["sites"].values()) + sum(
        s["sites"] for s in leaf["params"]["scopes"]) == q["rotations"]
    bare = view_of(P, full, leaf=LEAF)["leaf"]
    assert "qft_exponent" in bare["sites"]


def test_the_leaf_agrees_with_the_global_method_on_the_same_census(tpl):
    """Three-way: the rotations leaf with the fallback method (every rotation a leaf site), `coherent_synthesis` with the
    global fallback method, and the by-hand law price the same expected T on the plain coherent run (two separate code
    paths over one census). Production change that would fail this: a divergence of the leaf's site classes from the
    method overlay's rotation count."""
    P, full = tpl
    leaf = view_of(P, full, leaf=LEAF)["leaf"]
    expected, _ = cs.priced_of(P, full, view_of(P, full), {"global": "fallback"})
    hand = full["T"] + int(full["rotations"]) * (FB(full["eps"]) - full["T_per_rotation"])
    assert leaf["rankedT"] == pytest.approx(expected["T"], rel=1e-12) == pytest.approx(hand, rel=1e-12)


def test_what_stays_refused_beside_the_leaf(tpl):
    """An exponent method beside a leaf and a catalytic step beside a method stay refused, by name; the guard lifts for the
    coherent reference run with a method only (`applies` is false for the measured route, the hybrid, and no method).
    Production change that would fail this: a guard lifted for the measured or hybrid routes, or for a mixed
    catalytic-and-method design."""
    P, full = tpl
    refused(lambda: view_of(P, full, fallback={"exponent": "fallback"}, leaf=LEAF), "R:leaf-exponent-method")
    refused(lambda: view_of(P, full, design={"step1": step()}, fallback={"work": "fallback"}, leaf=LEAF),
            "R:fallback-catalytic-step")
    assert not cl.applies(measured=True, hybrid=None, fallback={"work": "fallback"})
    assert not cl.applies(measured=False, hybrid=object(), fallback={"work": "fallback"})
    assert not cl.applies(measured=False, hybrid=None, fallback=None)
    assert not cl.applies(measured=False, hybrid=None, fallback={"work": "ross_selinger"})
    assert cl.applies(measured=False, hybrid=None, fallback={"work": "fallback"})


def test_the_frozen_module_is_restored_after_every_call(tpl):
    """The lift is a context: after a priced call, and after a refused one, `full_leaf_overlay.need` is its own function and
    the frozen module still refuses a method on the coherent run by `R:fallback-route`. Production change that would fail
    this: a lift that leaks out of the call (every later leaf check would be unguarded)."""
    P, full = tpl
    real = fl.need
    view_of(P, full, design={"data": CAT}, fallback={"work": "fallback"}, leaf=LEAF)
    assert fl.need is real
    refused(lambda: view_of(P, full, fallback={"exponent": "fallback"}, leaf=LEAF), "R:leaf-exponent-method")
    assert fl.need is real
    v = view_of(P, full, design={"data": CAT})
    refused(lambda: fl.price(P, full, v, LEAF, design={"data": CAT}, measured=False, fallback={"work": "fallback"}),
            "R:fallback-route")


def test_the_leaf_scopes_of_a_coherent_selection_refuse_the_exponent_method():
    """`coherent_leaf_overlay.leaf_scopes` is the base answer except for an exponent rotation backend, refused by name.
    Production change that would fail this: an exponent method passing the leaf's scope reader."""
    base = {"schema": "forshor.full-run-selection/v1",
            "design": {"schema": "forshor.design-local/v1", "qft": {"work": {"rotation_backend": "fallback"}}}}
    assert cl.leaf_scopes(base) == fl.leaf_scopes(base) == {"work": "fallback"}
    bad = {"schema": "forshor.full-run-selection/v1",
           "design": {"schema": "forshor.design-local/v1", "qft": {"exponent": {"rotation_backend": "fallback"}}}}
    refused(lambda: cl.leaf_scopes(bad), "R:leaf-exponent-method")


def test_cma_beside_a_design_and_a_method_prices_and_closes(tpl):
    """A cma leaf beside a family design and a Step 2 method (the enumeration of the steps' rounds runs, about twenty
    seconds): priced, ledger inside the pool. Production change that would fail this: the cma route guard lifted without
    the ledger (`ledger_holds`) or the qubit rule holding."""
    P, full = tpl
    b = view_of(P, full, design={"data": CAT}, fallback={"step2": "fallback"}, leaf=CMA)["leaf"]
    assert b["form"] == "cma" and fl.ledger_holds(b) and b["rankedT"] > 0
    assert b["params"]["route"] == "reference-coherent"
