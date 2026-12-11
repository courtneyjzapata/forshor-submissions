"""The signed-product leaf (`submittedPhaseLeaf := .signedProduct`) through the real verification and publication, on the recorded
exports and Lean sources of `test_phase_leaf_publication` (band policies on the reference run and the HRS-PP-hybrid, coherent and
measured readout): bound at verification, priced on the PhaseProduct board and the full board by `signed_product_overlay`
UNPATCHED, ranked, archived with its leaf axis, refused by name where it is not offered. The expected numbers are recomputed here
from the published census (widths and calls), never from the overlay's own block.

WHAT IS REAL: the recorded compiled exports, every gate, binding, overlay and the request. ADDED: the `submitted_phase_leaf` key
and the `def submittedPhaseLeaf ...` line. STOOD IN FOR: ForShor's build, the STO mirror, the publisher."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import _hybrid_support as S_  # noqa: F401
import test_hybrid_publication as H
from test_hybrid_publication import ctx, publisher  # noqa: F401  (fixtures)
from test_phase_leaf_publication import BASES, dump, published, verified, with_leaf, without_source

import intake_v2
from export_v2 import mapping, phase_leaf as L, signed_product_leaf as S, signed_product_overlay as O

pytestmark = pytest.mark.slow

SELECTION = {"schema": L.SCHEMA, "form": S.FORM}
VALUE = f".{S.NAME}"


def build(ctx, publisher, monkeypatch, tmp_path, base):  # noqa: F811
    doc, text, readout = BASES[base]()
    _v, plain, plain_archive = published(ctx, publisher, monkeypatch, tmp_path / "plain", doc, text, readout)
    ldoc, ltext = with_leaf(doc, text, copy.deepcopy(SELECTION), VALUE)
    v, request, archive = published(ctx, publisher, monkeypatch, tmp_path / "leaf", ldoc, ltext, readout)
    return doc, text, readout, ldoc, ltext, v, request, archive, plain, plain_archive


@pytest.mark.parametrize("base", sorted(BASES))
def test_the_leaf_is_verified_and_published_on_both_boards_and_moves_only_its_own_numbers(ctx, publisher, monkeypatch, tmp_path, base):  # noqa: F811
    """Fails if the declared leaf is not bound at verification, not priced on every PhaseProduct panel and every full panel at the
    design delta, not ranked, not archived with its axis, or moves any number other than T and Q (the rotations, the ledger, the
    verification and every other block are the plain request's)."""
    _d, _t, _r, ldoc, _lt, v, request, archive, plain, plain_archive = build(ctx, publisher, monkeypatch, tmp_path, base)
    assert v["localPhaseLeafQualification"] == intake_v2.leaf_qualification(ldoc)
    assert v["localPhaseLeafQualification"]["pricingRule"] == O.RULE and v["localPhaseLeafQualification"]["form"] == S.FORM
    assert {(p["board"], p["delta"]) for p in request["priced"]} == \
        {(p["board"], p["delta"]) for p in plain["priced"] if p["delta"] == mapping.DESIGN_DELTA}
    before = {(p["board"], p["delta"]): p for p in plain["priced"]}
    for p in request["priced"]:
        old = before[(p["board"], p["delta"])]
        panel, row = p["panel"], p["row"]
        block = panel["leaf"] if p["board"] == "pp" else panel["fullRun"]["leaf"]
        assert block["form"] == S.FORM and "method" not in block and mapping.leaf_declaration_of(block) == {"form": S.FORM}
        shell_delta, extra = block["params"]["shellDeltaT"], block["params"]["extraQubits"]
        assert shell_delta < 0 and extra >= 0
        assert row["T"] == block["rankedT"] == pytest.approx(old["row"]["T"] + shell_delta, rel=1e-12)
        assert row["qubits"] == block.get("qubits", old["row"]["qubits"]) == old["row"]["qubits"] + extra
        assert row.get("tKind") == old["row"].get("tKind") or (row.get("tKind") == "expected")
        bare = lambda q: {k: v for k, v in q.items() if k not in ("leaf", "verification", "fullRun")}  # noqa: E731
        assert bare(panel) == bare(old["panel"])
        if p["board"] == "full":
            assert without_source({k: v for k, v in panel["fullRun"].items() if k != "leaf"}) == \
                without_source(old["panel"]["fullRun"])
            assert sum(s["deltaT"] for s in block["sites"].values()) == shell_delta
            assert mapping.leaf_record_ok(block["sites"]) and mapping.leaf_record_ok(block["params"])
            assert block["params"]["baseT"] == pytest.approx(old["row"]["T"], rel=1e-12)
            assert block["params"]["baseQubits"] == old["row"]["qubits"]
        else:
            assert "sites" not in block and panel["fullRun"] is None
    assert archive == {**plain_archive, "leaf": SELECTION}
    assert request["archive"] == plain["archive"] and "leaf" not in request["archive"]
    dump(f"signed-product-{base}", request)


@pytest.mark.parametrize("base", sorted(BASES))
def test_the_pp_board_saves_24w_minus_16_per_leaf_and_charges_2w_plus_1_when_it_binds(ctx, publisher, monkeypatch, tmp_path, base):  # noqa: F811
    """Fails if the PhaseProduct board's saving is not (24 w - 16) per w x w leaf call, or its Q charge is not read off the
    standalone serial layout (2 w + 1 above the leaf the layout already holds, only if the leaf phase is the peak)."""
    _d, _t, _r, _ld, _lt, _v, request, _a, plain, _pa = build(ctx, publisher, monkeypatch, tmp_path, base)
    for p in request["priced"]:
        if p["board"] != "pp":
            continue
        panel = p["panel"]
        block = panel["leaf"]
        w, calls = panel["leafWidth"], panel["leafCalls"]
        shapes = block["params"]["shapes"]
        assert shapes == [{"lx": w, "lz": w, "leaves": calls, "shellT": S.shell_leaf_t_square(w), "boardT": S.board_leaf_t_square(w)}]
        assert block["params"]["shellDeltaT"] == -(24 * w - 16) * calls
        assert block["params"]["extraQubits"] in (0, S.shell_qubit_charge(w, w)) or block["params"]["extraQubits"] < S.shell_qubit_charge(w, w)
        assert block["tKind"] == "deterministic" and block["ledger"] == {"rule": O.LEDGER_RULE}
        assert mapping.leaf_record_ok(block["params"]) and mapping.leaf_record_ok(block["ledger"])


@pytest.mark.parametrize("base", ["hybrid-coherent", "hybrid-measured"])
def test_the_hybrid_q_charge_is_the_timeline_recomputed_from_the_published_sites(ctx, publisher, monkeypatch, tmp_path, base):  # noqa: F811
    """Fails if the hybrid's extra qubits are not what its own 14-term timeline gives with each census row's largest leaf charged
    (and, coherent, the exponent IQFT): recomputed here from the published sites and `designedTerms`, with the charge formula."""
    _d, _t, _r, _ld, _lt, _v, request, _a, _plain, _pa = build(ctx, publisher, monkeypatch, tmp_path, base)
    full = next(p for p in request["priced"] if p["board"] == "full")["panel"]["fullRun"]
    block, h = full["leaf"], full["hybrid"]
    terms = dict(h["timeline"]["designedTerms"])
    old = max([h["timeline"]["peakExtra"] + h["workspaceQubits"], *terms.values()] +
              ([h["timeline"]["exponentQftPeak"]] if base == "hybrid-coherent" else []))
    new_terms = dict(terms)
    iqft = 0
    for key, site in block["sites"].items():
        charge = max(S.shell_qubit_charge(r["lx"], r["lz"]) for r in block["params"][f"shapes_{key}"])
        assert site["charge"] == charge
        slot = key[len("hybrid_"):]
        if slot == "iqft":
            iqft = charge
        else:
            new_terms[slot] = new_terms[slot] + charge
    new = max([h["timeline"]["peakExtra"] + h["workspaceQubits"], *new_terms.values()] +
              ([h["timeline"]["exponentQftPeak"] + iqft] if base == "hybrid-coherent" else []))
    assert block["params"]["extraQubits"] == new - old
    # every site's saving is its shapes' leaves times the engine's per-leaf difference
    for key, site in block["sites"].items():
        assert site["deltaT"] == sum((r["shellT"] - r["boardT"]) * r["leaves"] * site["calls"] for r in block["params"][f"shapes_{key}"])


def test_the_reference_sites_are_the_four_steps_and_the_native_qft_families(ctx, publisher, monkeypatch, tmp_path):  # noqa: F811
    """Fails if a leaf site is dropped or invented on the reference run (every step's leaves and every native QFT family's twiddles;
    the exponent family only on the coherent run)."""
    for base, families in (("coherent", {"data", "work", "scratch", "exponent"}), ("measured", {"data", "work", "scratch"})):
        _d, _t, _r, _ld, _lt, _v, request, _a, _p, _pa = build(ctx, publisher, monkeypatch, tmp_path / base, base)
        full = next(p for p in request["priced"] if p["board"] == "full")["panel"]["fullRun"]
        assert set(full["leaf"]["sites"]) == {"step1", "step2", "step4", "step5"} | {f"qft_{f}" for f in families}


# ----------------------------------------------------------------------------------------------- refusals
def run_verify(monkeypatch, tmp_path, doc, text, readout):
    monkeypatch.setattr(intake_v2, "forshor_build", lambda *a, **kw: copy.deepcopy(doc))
    return intake_v2.verify_submission(None, lean_policy=text.decode(), login=H.LOGIN, tree=tmp_path, workdir=tmp_path / "v",
                                       forshor_tree=tmp_path, qualify_readout=readout,
                                       run_mirror_fn=lambda *a, **kw: {"record": {}}, log=lambda s: None)


@pytest.mark.parametrize("case, match", [
    ("unbound-source", intake_v2.LEAF_BINDING_MISMATCH),        # the file declares the leaf, the export names none
    ("unbound-export", intake_v2.LEAF_BINDING_MISMATCH),        # the export names the leaf, the file does not
    ("other-form", intake_v2.LEAF_BINDING_MISMATCH),            # the file declares the leaf, the export names another
    ("method", f"{S.CLASS}-malformed"),
    ("twice", f"{S.CLASS}-twice"),
])
def test_the_binding_refusals_by_name(ctx, monkeypatch, tmp_path, case, match):  # noqa: F811
    """Fails if a leaf the file does not declare, a declared leaf the export lacks or contradicts, a method or ceiling on the
    form, or the form beside the legacy primitive selector passes the verifier."""
    doc, text, readout = BASES["coherent"]()
    if case == "unbound-source":
        doc, text = with_leaf(doc, text, None, VALUE)
    elif case == "unbound-export":
        doc, text = with_leaf(doc, text, copy.deepcopy(SELECTION), ".uniform")
    elif case == "other-form":
        doc, text = with_leaf(doc, text, {"schema": L.SCHEMA, "form": "rotations", "method": "fallback"}, VALUE)
    elif case == "method":
        doc, text = with_leaf(doc, text, {**SELECTION, "method": "fallback"}, VALUE)
    else:
        doc, text = with_leaf(doc, text, copy.deepcopy(SELECTION), VALUE)
        doc["submitted_primitive"] = dict(L.UNIFORM_SELECTION)
    with pytest.raises(intake_v2.Refused) as caught:
        run_verify(monkeypatch, tmp_path, doc, text, readout)
    assert match in caught.value.reason


def test_a_receipt_whose_leaf_record_is_not_rederived_is_refused(ctx, publisher, monkeypatch, tmp_path):  # noqa: F811
    """Fails if a receipt that carries a forged qualification (another form, another rule hash, none) is published."""
    doc, text, readout = BASES["coherent"]()
    ldoc, ltext = with_leaf(doc, text, copy.deepcopy(SELECTION), VALUE)
    for forge in (lambda q: q.update(form="cma"), lambda q: q.update(ruleSha256="0" * 64), lambda q: q.update(pricingRule="x"),
                  lambda q: q.update(paramsSha256="0" * 64)):
        v = verified(ctx, monkeypatch, tmp_path / str(id(forge)), ldoc, ltext, readout)
        forge(v["localPhaseLeafQualification"])
        with pytest.raises(intake_v2.Refused, match=intake_v2.LEAF_PUBLICATION_REFUSAL):
            publisher.publish(v, tmp_path)
    v = verified(ctx, monkeypatch, tmp_path / "plain", doc, text, readout)
    v["localPhaseLeafQualification"] = intake_v2.leaf_qualification(ldoc)
    with pytest.raises(intake_v2.Refused, match=intake_v2.LEAF_PUBLICATION_REFUSAL):
        publisher.publish(v, tmp_path)


# ----------------------------------------------------------------------------------------------- golden
GOLDEN = Path(__file__).parent / "data" / "signed_product_golden.json"


def golden_of(request):
    """The numbers a reviewer reads: per priced board and delta, the row (T, Q) and the leaf block's own price lines."""
    out = {}
    for p in request["priced"]:
        block = p["panel"]["leaf"] if p["board"] == "pp" else p["panel"]["fullRun"]["leaf"]
        out[f"{p['board']}@{p['delta']}"] = {
            "T": p["row"]["T"], "qubits": p["row"]["qubits"], "tKind": p["row"].get("tKind"), "rankedT": block["rankedT"],
            "shellDeltaT": block["params"]["shellDeltaT"], "extraQubits": block["params"]["extraQubits"],
            "baseT": block["params"].get("baseT"), "baseQubits": block["params"].get("baseQubits"),
            "sites": {k: [v["deltaT"], v["charge"]] for k, v in sorted(block.get("sites", {}).items())}}
    return out


@pytest.mark.parametrize("base", sorted(BASES))
def test_the_golden_numbers_of_the_four_recorded_runs(ctx, publisher, monkeypatch, tmp_path, base):  # noqa: F811
    """Fails if any number of the shell leaf's price on a recorded run moves (the recorded fixtures are the runs; regenerate
    with SIGNED_PRODUCT_GOLDEN=write only for a reviewed change of the rule or the fixtures)."""
    import os
    *_, request, _a, _p, _pa = build(ctx, publisher, monkeypatch, tmp_path, base)
    got = golden_of(request)
    if os.environ.get("SIGNED_PRODUCT_GOLDEN") == "write":
        old = json.loads(GOLDEN.read_text()) if GOLDEN.exists() else {}
        GOLDEN.write_text(json.dumps({**old, base: got}, indent=1, sort_keys=True) + "\n")
    assert json.loads(GOLDEN.read_text())[base] == json.loads(json.dumps(got))


# ----------------------------------------------------------------------------------------------- a tree
def test_a_tree_with_the_leaf_is_priced_on_every_phase_product_panel_as_a_band_policy_is(monkeypatch, tmp_path):
    """The tree route binds the declaration with the same functions and prices it with the tree's own provider: each PhaseProduct panel
    carries the leaf block, T drops by (24 w - 16) per leaf call of that panel's leaf census, the kernel-checked Q label is kept exactly
    when the leaf adds no qubit, and nothing else of the panel moves. Fails if the dispatch of the tree branch is lost or prices it at the
    default."""
    from tree_route import starter
    from tree_route.tests.test_tree_publish import published as tree_published, record_for, tree_source
    raw = starter.EXAMPLES["mixed"]()
    source = tree_source(raw, ("ForShor.ShorVerification.Framework.PhaseLeaf",),
                         (f"def submittedPhaseLeaf : Shor.PhaseLeaf := {VALUE}",))
    v, model = record_for(tmp_path / "leaf", raw, {L.LEAF_KEY: copy.deepcopy(SELECTION)}, source=source)
    assert v["status"] == "success", v.get("detail")
    assert v["localPhaseLeafQualification"]["leaf"] == SELECTION
    request, archive = tree_published(v, model, monkeypatch)
    pv, pmodel = record_for(tmp_path / "plain", raw)
    plain, plain_archive = tree_published(pv, pmodel, monkeypatch)
    assert archive == {**plain_archive, "leaf": SELECTION}
    before = {(p["board"], p["delta"]): p for p in plain["priced"]}
    for p in request["priced"]:
        old = before[(p["board"], p["delta"])]
        panel = p["panel"]
        block = panel["leaf"] if p["board"] == "pp" else panel["fullRun"]["leaf"]
        assert block["form"] == S.FORM and block["tKind"] == "deterministic"
        delta, extra = block["params"]["shellDeltaT"], block["params"]["extraQubits"]
        assert p["row"]["T"] == pytest.approx(old["row"]["T"] + delta, rel=1e-12) and delta < 0
        assert p["row"]["qubits"] == old["row"]["qubits"] + extra
        if p["board"] == "pp":
            assert block["params"]["shapes"] and sum(
                r["leaves"] * (r["shellT"] - r["boardT"]) for r in block["params"]["shapes"]) == delta
            assert ("qubits" in block) == (extra > 0)
            ignore = ("leaf", "verification", "qubitsLabel", "qubitsRule")
            assert ("TreePolicyQubits.qubits" in panel["qubitsLabel"]) == ("qubits" not in block)
            assert {k: x for k, x in panel.items() if k not in ignore} == {k: x for k, x in old["panel"].items() if k not in ignore}
    dump("signed-product-tree", request)
