"""Seam checks of the freed coherent selections (rows G1, G2, G3): the export shape gate (`coherent_design_overlay.export_problem`),
the intake gates that read it (`check_coherent_full_run_export`, `check_coherent_hybrid_methods`, `readout_route_gate`), the
conversion that splits methods off the design (`compiled_full_run`, `fallback_rotations`), the hybrid binding, and the leaf's scope
reader. Nothing is priced and no Lean runs (the prices are `export_v2/pytests/test_coherent_freeing.py`). Each test names the
production change that would fail it, and every group holds a negative control: a shape that must stay refused, or a route that must
not change.

    python -m pytest test_intake_coherent_freeing.py -q      (from evaluation/)
"""
import copy
import json
from pathlib import Path
import sys

import pytest

EVAL = Path(__file__).resolve().parent
sys.path.insert(0, str(EVAL))
sys.path.insert(0, str(EVAL.parent))
sys.path.insert(0, str(EVAL / "starter" / "pack" / "harness"))
import intake_v2  # noqa: E402
from export_v2 import coherent_design_overlay as cd, coherent_leaf_overlay as cl  # noqa: E402

DROPIN = EVAL / "starter" / "pack" / "examples" / "forshor_dropin.policy.json"
RS = {"backend": "ross_selinger", "target": "exact"}
CAT = {"backend": "catalytic", "target": "exact"}
CAT_A = {"backend": "catalytic", "target": "approximate", "max_error": "25e-5"}
STEP = {"backend": "catalytic", "max_error": "1e-3"}


@pytest.fixture(scope="module")
def base():
    return json.loads(DROPIN.read_text())


def sel(**body):
    return {"schema": "forshor.full-run-selection/v1", "design": {"schema": "forshor.design-local/v1", **body}}


def doc(base, selection, *, hybrid=False):
    out = {**base, "schema": "forshor.policy-submission/v1", "submitted_readout": "coherent", "submitted_full_run": selection}
    if hybrid:
        out.update({"submitted_comparator": "HRS-PP-hybrid", "hybrid": {"schema": "forshor.hybrid/v1", "provider": "balanced"}})
    return out


def refusal(fn):
    with pytest.raises(intake_v2.Refused) as caught:
        fn()
    return caught.value.reason


FREED = {
    "families": sel(qft={"data": CAT_A, "work": CAT_A, "scratch": CAT_A}),
    "exponent-and-family": sel(qft={"exponent": CAT, "data": RS}),
    "steps": sel(phase_product={"step1": STEP, "step5": STEP}),
    "exponent-and-steps": sel(qft={"exponent": CAT_A}, phase_product={"step2": STEP}),
    "global-method": sel(synthesis={"global": "fallback"}),
    "family-method": sel(qft={"data": {"rotation_backend": "fallback"}}),
    "exponent-method": sel(qft={"exponent": {"rotation_backend": "fallback"}}),
    "step-method": sel(phase_product={"step1": {"backend": "fallback"}, "step5": {"backend": "fallback"}}),
}


# ---- the shape gate (`export_problem`)
@pytest.mark.parametrize("name", list(FREED))
def test_export_problem_admits_the_printed_shapes(base, name):
    """ForShor's printed design bodies (qft, phase_product, synthesis; no other key) are well formed. Production change that
    would fail this: a shape gate narrower than what `FullRunDesign` prints beside the coherent readout."""
    assert cd.export_problem(doc(base, FREED[name])) is None


@pytest.mark.parametrize("selection", [
    sel(), sel(qft={}), sel(modmul="quotientExact", qft={"data": CAT}), sel(qft={"bogus": CAT}), sel(qft={"comparator": CAT}),
    {"schema": "forshor.full-run-selection/v1", "profile": "quotient-exact"},
    {"schema": "forshor.full-run-selection/v1", "design": {"qft": {"data": CAT}}},
    {"schema": "forshor.full-run-selection/v0", "design": {"schema": "forshor.design-local/v1", "qft": {"data": CAT}}},
    {**sel(qft={"data": CAT}), "extra": 1}, sel(phase_product=[1]), sel(synthesis="fallback"),
])
def test_export_problem_names_what_is_not_a_design_body(base, selection):
    """An empty body, a topology key, a family the reference run does not have (`comparator` is the hybrid's), a profile, a
    missing or wrong schema, an extra key and a non-object part each yield a reason. Production change that would fail this:
    a shape gate that lets any of them reach the converter."""
    assert isinstance(cd.export_problem(doc(base, selection)), str)


def test_the_hybrid_takes_comparator_where_the_reference_takes_scratch(base):
    """The family set depends on the multiplier: scratch on the reference run, comparator beside the hybrid. Production change
    that would fail this: one family list for both."""
    scratch, comparator = sel(qft={"scratch": CAT_A}), sel(qft={"comparator": CAT})
    assert cd.export_problem(doc(base, scratch)) is None and isinstance(cd.export_problem(doc(base, comparator)), str)
    assert cd.export_problem(doc(base, comparator, hybrid=True), hybrid=True) is None
    assert isinstance(cd.export_problem(doc(base, scratch, hybrid=True), hybrid=True), str)


# ---- the intake gates
@pytest.mark.parametrize("name", list(FREED))
def test_the_readout_route_gate_admits_the_freed_selections(base, name):
    """`readout_route_gate` rules on a coherent export with a freed selection: the reference run says "coherent design" for
    anything not a method alone (methods alone are the converter's `fallback`, no design). Production change that would fail
    this: the route gate refusing a freed shape."""
    got = intake_v2.readout_route_gate(doc(base, FREED[name]))
    assert got is True


@pytest.mark.parametrize("selection", [sel(), sel(qft={"bogus": CAT}), sel(modmul="x", qft={"data": CAT})])
def test_the_readout_route_gate_still_refuses_what_is_no_design(base, selection):
    """Negative control: the refusals that stay name the coherent readout. Production change that would fail this: a gate
    that admits an empty body, an unknown family or a topology key."""
    assert refusal(lambda: intake_v2.readout_route_gate(doc(base, selection))).startswith(intake_v2.COHERENT_DESIGN_REFUSAL)


def test_the_semiclassical_route_keeps_its_exponent_refusal(base):
    """Beside the semiclassical readout the exponent family and its rotation backend stay refused (the converter's and the
    split's own refusals); the coherent changes never run on it. Production change that would fail this: the coherent
    converter reached on a semiclassical export (RULE: the semiclassical run has no exponent register)."""
    doc_ = {**base, "schema": "forshor.policy-submission-semiclassical/v1", "submitted_readout": "semiclassical"}
    for selection in (sel(qft={"exponent": CAT}), sel(qft={"exponent": {"rotation_backend": "fallback"}})):
        assert not intake_v2.coherent_full_run({**doc_, "submitted_full_run": selection})
        with pytest.raises(intake_v2.Refused):
            intake_v2.compiled_full_run({**doc_, "submitted_full_run": selection}, measured=True)
    assert "exponent" in refusal(lambda: intake_v2.fallback_rotations(
        {**doc_, "submitted_full_run": sel(qft={"exponent": {"rotation_backend": "fallback"}})}))


# ---- the conversion
def test_the_coherent_conversion_prices_designs_and_sets_methods_aside(base):
    """`compiled_full_run` gives the engine design for the families and steps of a coherent selection, with the methods split
    off (they are priced by `fallback`); all-default designs collapse to None. Production change that would fail this: a
    method left in the design (a silent default), or a step dropped by the split."""
    _, design = intake_v2.compiled_full_run(doc(base, FREED["exponent-and-steps"]))
    assert design["exponent"] == CAT_A and design["step2"] == STEP
    _, design = intake_v2.compiled_full_run(doc(base, FREED["exponent-method"]))
    assert design is None
    _, design = intake_v2.compiled_full_run(doc(base, sel(qft={"data": CAT_A, "exponent": {"rotation_backend": "fallback"}})))
    assert design == {"data": CAT_A}


def test_the_coherent_split_names_the_exponent_site_and_the_semiclassical_split_refuses_it(base):
    """`fallback_rotations` on a coherent export names `exponent` as a site; on a semiclassical export the same selection is
    refused by name. Production change that would fail this: the coherent split reached from the semiclassical route, or a
    coherent split that drops the exponent site."""
    _, rotations = intake_v2.fallback_rotations(doc(base, FREED["exponent-method"]))
    assert rotations == {"exponent": "fallback"}
    _, rotations = intake_v2.fallback_rotations(doc(base, FREED["global-method"]))
    assert rotations == {"global": "fallback"}
    semiclassical = {**base, "schema": "forshor.policy-submission-semiclassical/v1", "submitted_readout": "semiclassical",
                     "submitted_full_run": FREED["exponent-method"]}
    assert "exponent" in refusal(lambda: intake_v2.fallback_rotations(semiclassical))


def test_a_catalytic_exponent_family_with_a_method_is_refused_by_name(base):
    """The exponent family catalytic and its method together: the kept phases are exact additions, so no rotation is left for
    the method. Production change that would fail this: the split pricing a method on a site the design removed."""
    bad = sel(qft={"exponent": {**CAT, "rotation_backend": "fallback"}})
    assert "R:fallback-catalytic" in refusal(lambda: intake_v2.fallback_rotations(doc(base, bad)))


# ---- the coherent HRS-PP-hybrid
def test_methods_beside_a_design_on_the_coherent_hybrid_are_checked_as_a_design(base):
    """A hybrid selection of methods and families passes `readout_route_gate`; a Step 4 method is a method on the hybrid's own P4
    sites (freeing A2/H5: kept, priced by `steps_compose`, no design), while a catalytic step is refused at the binding (see the next
    test). Production change that would fail this: the methods gate refusing the families (the old "methods alone" rule) or reading
    a Step 4 method as a design."""
    both = sel(qft={"data": CAT_A, "comparator": CAT}, synthesis={"global": "fallback"})
    assert intake_v2.readout_route_gate(doc(base, both, hybrid=True)) is False
    step4 = sel(phase_product={"step4": {"backend": "fallback"}})
    assert intake_v2.readout_route_gate(doc(base, step4, hybrid=True)) is False        # freeing:A2 (was a Step 4 refusal)


def test_the_hybrid_binds_every_family_and_refuses_a_step_it_cannot_price(base):
    """`compiled_comparator` hands the overlay data, work, comparator and exponent choices (a rotation backend alone names no
    choice); a catalytic step beside the hybrid is refused at the binding, never dropped. Production change that would fail
    this: a binding that silently ignores `phase_product` (the step would be priced as the default)."""
    got = intake_v2.compiled_comparator(doc(base, sel(qft={"exponent": CAT, "data": CAT_A, "comparator": CAT}), hybrid=True))
    assert got["design"] == {"exponent": CAT, "data": CAT_A, "comparator": CAT}
    got = intake_v2.compiled_comparator(doc(base, sel(qft={"exponent": {"rotation_backend": "fallback"}}), hybrid=True))
    assert got["design"] in ({}, None)
    assert "Step 4" in refusal(lambda: intake_v2.compiled_comparator(doc(base, sel(phase_product={"step1": STEP}), hybrid=True)))
    assert refusal(lambda: intake_v2.compiled_comparator(doc(base, sel(qft={"scratch": CAT_A}), hybrid=True)))


# ---- the leaf
def test_the_leaf_scope_reader_refuses_only_the_exponent_method(base):
    """Beside a leaf a coherent selection reads as the base reader reads it, except the exponent site's method, which is
    refused by name. Production change that would fail this: an exponent method priced beside a leaf (the leaf's terms do not
    name that site), or a reader that changes what other selections give."""
    from export_v2 import full_leaf_overlay as fl
    for name in ("family-method", "step-method", "global-method", "families"):
        assert cl.leaf_scopes(FREED[name]) == fl.leaf_scopes(FREED[name])
    with pytest.raises(ValueError, match="R:leaf-exponent-method"):
        cl.leaf_scopes(FREED["exponent-method"])
    assert "R:leaf-exponent-method" in refusal(lambda: intake_v2.check_leaf_prices(
        None, {**doc(base, FREED["exponent-method"]), "submitted_phase_leaf": {"schema": "forshor.phase-leaf/v1",
                                                                              "form": "rotations", "method": "fallback"}}))
