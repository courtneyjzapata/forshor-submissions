"""The note on a catalytic family's published synthesis site (`synthesis_note`, row E2): off by default (the site's
`synthesisPriceSchema.sites` is a strict object), and, when on, only on the entries that hold 0 rotations because their family
is catalytic. Every test names the production change that would fail it.
"""
import copy
import json

import pytest

from export_v2 import fallback_overlay as fo, full_run_design, pricing, readout_qft_overlay as rq, synthesis_note as sn

import _hybrid_support as S

SEL = "forshor.full-run-selection/v1"
BODY = "forshor.design-local/v1"
CAT = {"backend": "catalytic", "target": "approximate", "max_error": "25e-5"}


def selection(body):
    return {"schema": SEL, "design": {"schema": BODY, **body}}


def fake_synthesis():
    return {"route": "reference-measured",
            "sites": {"data": {"method": "ross_selinger", "rotations": 0, "tPerRotation": 100.0},
                      "work": {"method": "fallback", "rotations": 7, "tPerRotation": 90.0},
                      "scratch": {"method": "ross_selinger", "rotations": 0, "tPerRotation": 100.0},
                      "rest": {"method": "fallback", "rotations": 9, "tPerRotation": 90.0}}}


BASE = {"families": {"data": {"construction": "bandedMerged"}, "work": {"construction": "banded"},
                     "scratch": {"construction": "native"}}}


def test_the_switch_is_off_and_the_block_is_the_same_object():
    """Fails if the note is emitted before the site accepts it (the strict site schema would refuse the panel)."""
    assert sn.ENABLED is False
    syn = fake_synthesis()
    assert sn.annotate(syn, BASE) is syn and "note" not in json.dumps(syn)


def test_a_note_only_on_a_zero_rotation_catalytic_family():
    """Fails if a native or banded family, a family with rotations, a site that is not a family, or an absent base gets a note."""
    syn = fake_synthesis()
    before = copy.deepcopy(syn)
    out = sn.annotate(syn, BASE, enabled=True)
    assert syn == before, "the argument is not mutated"
    assert out["sites"]["data"]["note"] == sn.CATALYTIC_NOTE
    for site in ("work", "scratch", "rest"):
        assert "note" not in out["sites"][site]
    assert {k: {a: b for a, b in v.items() if a != "note"} for k, v in out["sites"].items()} == before["sites"]
    assert sn.annotate(syn, None, enabled=True) is syn and sn.annotate(syn, {}, enabled=True) is syn
    flat = {"families": {"data": {"construction": "bandedMerged"}}}
    syn2 = {"sites": {"data": {"method": "ross_selinger", "rotations": 5, "tPerRotation": 1.0}}}
    assert sn.annotate(syn2, flat, enabled=True) is syn2, "a catalytic family that holds rotations is not 'priced at zero'"


@pytest.mark.slow
def test_on_a_real_catalytic_family_with_an_explicit_default_method():
    """The real view of a design whose scratch family is catalytic with `rotation_backend: ross_selinger` beside a global
    fallback method publishes that site with 0 rotations; with the switch on it carries the note, and nothing else moves."""
    P, full = S.template_policy(), S.coherent_of("template")
    sel = selection({"qft": {"scratch": {**CAT, "rotation_backend": "ross_selinger"}}, "synthesis": {"global": "fallback"}})
    stripped, rotations = fo.split_rotations(sel)
    design = rq.design_of_measured(stripped)
    v = {k: full.get(k) for k in pricing.FULL_KEYS}
    pricing.full_hooks(P, full, v, "1e-2", measured=True, design=design, fallback=rotations)
    sites = v["synthesis"]["sites"]
    assert sites["scratch"]["rotations"] == 0 and sites["scratch"]["method"] == "ross_selinger" and "note" not in sites["scratch"]
    out = sn.annotate(v["synthesis"], v["readoutQft"], enabled=True)
    assert out["sites"]["scratch"]["note"] == sn.CATALYTIC_NOTE and "note" not in out["sites"]["rest"]
    stripped_out = copy.deepcopy(out)
    del stripped_out["sites"]["scratch"]["note"]
    assert stripped_out == v["synthesis"]
