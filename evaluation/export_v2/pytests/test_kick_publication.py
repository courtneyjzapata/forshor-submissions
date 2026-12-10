"""The selective kick (`phase_product.step2|step4 = {"backend": "selective_kick", "max_gradient_bits": b}`) through the real
verification and publication (`intake_v2.verify_submission` -> `publish_verification`), on the recorded measured export and Lean
source of `test_hybrid_publication`: bound at verification, priced by `kick_overlay` UNPATCHED beside the measured readout, ranked,
archived on the `steps` axis, refused by name where it is not offered, and forgery-checked at the results mapping.

WHAT IS REAL: the recorded compiled export and the Lean source ForShor compiled to print it, every gate, binding, overlay and the
request. ADDED: the `submitted_full_run` key (the body ForShor's `FullRunDesign.jsonWithKicks` prints; the Lean print of
`data/kick_print_h3.json.gz` is read by the same reader below) and the `def submittedFullRunDesign ...` line. STOOD IN FOR:
ForShor's build, the STO mirror, the publisher."""
from __future__ import annotations

import copy
import gzip
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import _hybrid_support as S_  # noqa: F401
import test_hybrid_publication as H
from test_hybrid_publication import ctx, publisher  # noqa: F401  (fixtures)
from test_phase_leaf_publication import BASES, dump, plain, with_line, verified, published, without_source

import intake_v2
from export_v2 import kick_overlay as K, mapping

DATA = Path(__file__).resolve().parent / "data"
FULL_RUN_IMPORT = "import ForShor.ShorVerification.Framework.FullRunDesign\n"
DESIGN_DEF = "def submittedFullRunDesign : Shor.FullRunDesign := {{ {fields} }}"


def kick_value(bits=None):
    return ".selectiveKick" if bits is None else f"(.selectiveKick {{ maxGradientBits := {bits} }})"


def with_kick(doc, text, kicks, *, bits=None):
    """`doc` and `text` with the kick design added: the compiled selection and the declaring line."""
    fields = ", ".join(f"{s} := some {kick_value(bits if bits is not None else b)}" for s, b in kicks.items())
    keys = {"submitted_full_run": K.selection_of_kicks(kicks)}
    return with_line(doc, text, DESIGN_DEF.format(fields=fields), keys, (FULL_RUN_IMPORT,))


def build(ctx, publisher, monkeypatch, tmp_path, kicks):  # noqa: F811
    doc, text, readout = BASES["measured"]()
    _v, plain_req, plain_archive = published(ctx, publisher, monkeypatch, tmp_path / "plain", doc, text, readout)
    kdoc, ktext = with_kick(doc, text, kicks)
    v, request, archive = published(ctx, publisher, monkeypatch, tmp_path / "kick", kdoc, ktext, readout)
    return doc, text, readout, kdoc, ktext, v, request, archive, plain_req, plain_archive


pytestmark = pytest.mark.slow


# ---------------------------------------------------------------------------------------------------- the Lean print
def test_the_lean_print_of_a_kick_is_read_by_the_reader():
    """The document ForShor printed for `{ step4 := some (.selectiveKick { maxGradientBits := 8 }) }` beside the semiclassical readout
    (`WS-Lean-train_evidence/h3_kick_print.json`, copied) is read as the kick it declares, passes the measured export gate and the
    kick's own pairing check, and converts to no QFT design."""
    printed = json.loads(gzip.decompress((DATA / "kick_print_h3.json.gz").read_bytes()))
    assert printed["submitted_full_run"] == K.selection_of_kicks({"step4": 8}) and printed["submitted_readout"] == "semiclassical"
    assert K.kicks_of_document(printed) == {"step4": 8}
    from policy_options import check_measured_full_run_export
    check_measured_full_run_export(printed)
    intake_v2.check_kick_beside(printed)
    selection, design = intake_v2.compiled_full_run(printed, measured=True)
    assert design is None and selection == printed["submitted_full_run"]


# ---------------------------------------------------------------------------------------------------- published rows
@pytest.mark.parametrize("kicks", [{"step4": 32}, {"step2": 32, "step4": 32}, {"step4": 8}])
def test_a_kick_is_verified_and_published_and_moves_only_its_own_numbers(ctx, publisher, monkeypatch, tmp_path, kicks):  # noqa: F811
    """Fails if the declared kick is not bound at verification, not priced on the full board at the design delta, not ranked, not
    archived on the `steps` axis, or moves any number other than T and Q (the ledger's rotations, the verification and every other
    block are the plain request's); the other boards and deltas are the plain request's panels byte for byte."""
    _d, _t, _r, kdoc, _kt, v, request, archive, plain, plain_archive = build(ctx, publisher, monkeypatch, tmp_path, kicks)
    dump("kick_" + "_".join(f"{s}_{b}" for s, b in sorted(kicks.items())), request)      # LEAF_REQUEST_DUMP=<dir>: the site's fixtures
    assert {(p["board"], p["delta"]) for p in request["priced"]} == {(p["board"], p["delta"]) for p in plain["priced"]}
    before = {(p["board"], p["delta"]): p for p in plain["priced"]}
    seen = 0
    for p in request["priced"]:
        old = before[(p["board"], p["delta"])]
        if not (p["board"] == "full" and p["delta"] == mapping.DESIGN_DELTA):
            bare = lambda q: without_source({k: v for k, v in q.items() if k != "verification"})  # noqa: E731
            assert bare(p["panel"]) == bare(old["panel"])
            continue
        seen += 1
        panel, row = p["panel"], p["row"]
        block = panel["fullRun"]["kick"]
        assert block["schema"] == mapping.KICK_SCHEMA and block["tKind"] == "deterministic"
        mapping.check_kick_block(block)
        d = block["params"]["deltaT"]
        assert row["T"] == block["rankedT"] == pytest.approx(old["row"]["T"] + d, rel=1e-12)
        assert row["qubits"] == block["qubits"] == old["row"]["qubits"] + block["params"]["gradientQubits"] + block["params"]["peakExtraQubits"]
        assert block["params"]["baseT"] == pytest.approx(old["row"]["T"], rel=1e-12)
        assert block["params"]["baseQubits"] == old["row"]["qubits"]
        assert set(block["steps"]) == set(kicks) and all(block["steps"][s]["maxGradientBits"] == b for s, b in kicks.items())
        assert block["params"]["exactShortTurns"] == 0 and block["params"]["identityTurns"] == 0          # the board instance
        assert "tKind" not in row and "expected" not in panel["fullRun"]
        without_kick = {k: val for k, val in panel["fullRun"].items() if k != "kick"}
        assert without_source(without_kick) == without_source(old["panel"]["fullRun"])
    assert seen == 1
    assert archive == {**plain_archive, "steps": {s: {"backend": "selective_kick", "max_gradient_bits": b} for s, b in kicks.items()}}
    assert request["archive"] == plain["archive"] or request["archive"].get("steps")


def test_a_kick_that_takes_no_turn_publishes_the_plain_price(ctx, publisher, monkeypatch, tmp_path):  # noqa: F811
    """GOLDEN (the board instance: no exact short turn, so a few gradient bits take no turn at all): the price is the plain price, with no
    gradient register, no preparation and no shell, and the block says so."""
    _d, _t, _r, _kd, _kt, _v, request, _a, plain, _pa = build(ctx, publisher, monkeypatch, tmp_path, {"step4": 4})
    p = next(x for x in request["priced"] if x["board"] == "full" and x["delta"] == mapping.DESIGN_DELTA)
    old = next(x for x in plain["priced"] if x["board"] == "full" and x["delta"] == mapping.DESIGN_DELTA)
    block = p["panel"]["fullRun"]["kick"]["params"]
    assert block["kicks"] == 0 and block["deltaT"] == 0 and block["gradientQubits"] == 0 and block["prepT"] == 0
    assert p["row"]["T"] == old["row"]["T"] and p["row"]["qubits"] == old["row"]["qubits"]


# ---------------------------------------------------------------------------------------------------- refusals by name
def run_verify(monkeypatch, tmp_path, doc, text, readout):
    monkeypatch.setattr(intake_v2, "forshor_build", lambda *a, **kw: copy.deepcopy(doc))
    return intake_v2.verify_submission(None, lean_policy=text.decode(), login=H.LOGIN, tree=tmp_path, workdir=tmp_path / "v",
                                       forshor_tree=tmp_path, qualify_readout=readout,
                                       run_mirror_fn=lambda *a, **kw: {"record": {}}, log=lambda s: None)


def with_selection(doc, mutate):
    doc = copy.deepcopy(doc)
    mutate(doc["submitted_full_run"]["design"])
    return doc


@pytest.mark.parametrize("case,cls", [
    ("step1", "R:kick-step"), ("step5", "R:kick-step"), ("bits3", "R:kick-bits"), ("bits33", "R:kick-bits"),
    ("fallback", "R:kick-method"), ("catalytic", "R:kick-design"),
])
def test_a_kick_the_gate_refuses_is_refused_by_name_before_the_build(ctx, case, cls):  # noqa: F811
    """Fails if a kick on Step 1 or 5, outside 4 to 32 bits, beside a synthesis method or beside a catalytic step passes the source
    gate, or is refused without its class."""
    from scripts.ci import policy_source
    doc, text, _readout = BASES["measured"]()
    fields = {"step1": "step1 := some .selectiveKick", "step5": "step5 := some .selectiveKick",
              "bits3": "step4 := some (.selectiveKick { maxGradientBits := 3 })",
              "bits33": "step4 := some (.selectiveKick { maxGradientBits := 33 })",
              "fallback": "step2 := some .fallback, step4 := some .selectiveKick",
              "catalytic": "step2 := some (.catalytic ⟨25, 5, by decide, by decide, by decide⟩), step4 := some .selectiveKick"}[case]
    _d, ktext = with_line(doc, text, DESIGN_DEF.format(fields=fields), {}, (FULL_RUN_IMPORT,))
    with pytest.raises(ValueError, match=cls):
        policy_source.validate(ktext.decode())


@pytest.mark.parametrize("case", ["coherent", "hybrid", "leaf"])
def test_a_kick_beside_what_it_is_not_priced_with_is_refused_at_the_gate(ctx, case):  # noqa: F811
    from scripts.ci import policy_source
    doc, text, _readout = BASES["measured"]() if case != "hybrid" else BASES["hybrid-measured"]()
    if case == "coherent":
        text = text.replace(b"semiclassical", b"coherent")
        match = "R:kick-route"
    elif case == "hybrid":
        match = "R:kick-design"
    else:
        doc, text = with_line(doc, text, "def submittedPhaseLeaf : Shor.PhaseLeaf := .rotations .fallback", {},
                              ("import ForShor.ShorVerification.Framework.PhaseLeaf\n",))
        match = "R:leaf-design"          # the leaf's own gate names the kick it is not priced beside
    _d, ktext = with_line(doc, text, DESIGN_DEF.format(fields="step4 := some .selectiveKick"), {}, (FULL_RUN_IMPORT,))
    with pytest.raises(ValueError, match=match):
        policy_source.validate(ktext.decode())


@pytest.mark.parametrize("form", [".selectiveKick", "(.selectiveKick)", "(.selectiveKick {})", "(.selectiveKick { maxGradientBits := 8 })",
                                  "(Shor.PhaseBackend.selectiveKick { maxGradientBits := 32 })",
                                  "(.selectiveKick { maxGradientBits := 8, shell := .signedProduct })"])
def test_the_forms_the_gate_admits(ctx, form):  # noqa: F811
    from scripts.ci import policy_source
    doc, text, _readout = BASES["measured"]()
    _d, ktext = with_line(doc, text, DESIGN_DEF.format(fields=f"step4 := some {form}"), {}, (FULL_RUN_IMPORT,))
    policy_source.validate(ktext.decode())
    assert policy_source.declared_full_run(ktext.decode()) is True


@pytest.mark.parametrize("case,stage,match", [
    ("undeclared", "format", "full-run design"),       # the export names a kick the file does not declare
    ("hybrid-key", "format", "submitted_comparator"),      # the comparator binding refuses it first: the file declares no comparator
    ("method-key", "format", "R:kick-method"),
    ("family-key", "format", "R:kick-design"),
    ("modmul", "format", "R:kick-design"),
    ("extra-key", "format", "R:kick-malformed"),
    ("bits-type", "format", "R:kick-bits"),
])
def test_a_forged_export_is_refused_at_verification(ctx, monkeypatch, tmp_path, case, stage, match):  # noqa: F811
    doc, text, readout = BASES["measured"]()
    kdoc, ktext = with_kick(doc, text, {"step4": 8})
    if case == "undeclared":
        ktext = text
    elif case == "hybrid-key":
        kdoc["submitted_comparator"] = "HRS-PP-hybrid"
    elif case == "method-key":
        kdoc = with_selection(kdoc, lambda d: d.update(synthesis={"global": "fallback"}))
    elif case == "family-key":
        kdoc = with_selection(kdoc, lambda d: d["qft"].update(data={"backend": "catalytic", "target": "exact"}))
    elif case == "modmul":
        kdoc = with_selection(kdoc, lambda d: d.update(modmul="quotient_stream"))
    elif case == "extra-key":
        kdoc = with_selection(kdoc, lambda d: d["phase_product"]["step4"].update(shell="board"))
    else:
        kdoc = with_selection(kdoc, lambda d: d["phase_product"]["step4"].update(max_gradient_bits="8"))
    with pytest.raises(intake_v2.Refused) as caught:
        run_verify(monkeypatch, tmp_path, kdoc, ktext, readout)
    assert caught.value.stage == stage and match in caught.value.reason


@pytest.mark.parametrize("key", ["COMPARATOR_KEY", "AQFT_KEY", "PRIMITIVE_KEY", "LEAF_KEY"])
def test_a_kick_beside_another_design_part_is_refused_at_the_pairing_check(key):
    """Fails if a compiled document that names a kick and the hybrid, an approximate-QFT driver, a full-board primitive or a leaf
    passes the verifier's pairing check."""
    printed = json.loads(gzip.decompress((DATA / "kick_print_h3.json.gz").read_bytes()))
    with pytest.raises(intake_v2.Refused) as caught:
        intake_v2.check_kick_beside({**printed, getattr(intake_v2, key): {}})
    assert caught.value.stage == "format" and "R:kick-design" in caught.value.reason


def test_a_kick_in_a_phasetripleproduct_document_is_refused_by_name():
    """Fails if a compiled PhaseTripleProduct document that names a kick passes the verifier's pairing check."""
    printed = json.loads(gzip.decompress((DATA / "kick_print_h3.json.gz").read_bytes()))
    intake_v2.check_kick_beside(printed)
    with pytest.raises(intake_v2.Refused) as caught:
        intake_v2.check_kick_beside({**printed, "schema": "forshor.ptp-policy-submission/v1"})
    assert caught.value.stage == "format" and "R:kick-ptp" in caught.value.reason


def test_a_kick_beside_the_coherent_readout_is_refused_at_the_mapping(ctx):  # noqa: F811
    from export_v2 import pricing
    with pytest.raises(ValueError, match="R:kick-route"):
        pricing.full_hooks(None, {}, {}, "1e-2", measured=False, kick={"step4": 8})


# ---------------------------------------------------------------------------------------------------- forgery matrix
@pytest.fixture(scope="module")
def priced_block():
    """A recorded kick block and its panel (the board instance, Step 4 at 32 bits)."""
    import gzip as gz
    from export_v2 import engine, pricing
    doc = json.loads(gz.decompress((DATA / "readout_submitted_931bbf1.json.gz").read_bytes()))["document"]
    policy = intake_v2.policy_from_document(engine.load(), doc)
    views = pricing.price_views(policy, "kick", "1e-2", ["full"], measured=True, kick={"step4": 32})
    full = json.loads(json.dumps(views["full"]["full"]))
    return full


def forged(full, mutate):
    full = copy.deepcopy(full)
    mutate(full["kick"])
    return full


FORGERIES = {
    "ranked-t-lowered": lambda b: b.update(rankedT=b["rankedT"] * 0.9),
    "ranked-t-raised-by-one": lambda b: b.update(rankedT=b["rankedT"] + 1.0),
    "qubits-lowered": lambda b: b.update(qubits=b["qubits"] - 1),
    "qubits-not-int": lambda b: b.update(qubits=float(b["qubits"])),
    "base-t-moved": lambda b: b["params"].update(baseT=b["params"]["baseT"] * 0.5),
    "base-qubits-moved": lambda b: b["params"].update(baseQubits=b["params"]["baseQubits"] + 1),
    "kicks-added": lambda b: b["params"].update(kicks=b["params"]["kicks"] + 1),
    "step-record-moved": lambda b: b["steps"]["step4"].update(kicks=b["steps"]["step4"]["kicks"] + 1),
    "delta-t-moved": lambda b: b["params"].update(deltaT=b["params"]["deltaT"] * 2),
    "shell-saving-positive": lambda b: b["params"].update(shellDeltaT=1),
    "gradient-register-hidden": lambda b: b["params"].update(gradientQubits=0),
    "tkind-expected": lambda b: b.update(tKind="expected"),
    "step-1-named": lambda b: b["steps"].update(step1=dict(b["steps"]["step4"])),
    "schema": lambda b: b.update(schema="forshor.phase-leaf-price/v1"),
    "extra-key": lambda b: b.update(note="x"),
    "prose-label": lambda b: b["params"].update(route="reference measured run"),
    "overspent": lambda b: b["ledger"].update(spent=b["ledger"]["pool"] * 1.01),
}


@pytest.mark.parametrize("name", sorted(FORGERIES))
def test_a_forged_kick_block_is_refused_when_ranked(priced_block, name):
    """Fails if a block whose arithmetic, shape or base disagrees with the panel's own is ranked."""
    mapping.ranked_price_of(priced_block)                                 # the honest block ranks
    with pytest.raises(ValueError):
        mapping.ranked_price_of(forged(priced_block, FORGERIES[name]))


def test_a_kick_block_beside_another_price_block_is_refused(priced_block):
    for extra in ({"leaf": {}}, {"primitive": {}}, {"expected": {}}, {"hybrid": {}}, {"aqft": {}}, {"qft": {}}):
        with pytest.raises(ValueError, match="R:kick-design|sliced"):
            mapping.ranked_price_of({**priced_block, **extra})
    no_readout = {k: v for k, v in priced_block.items() if k != "readout"}
    with pytest.raises(ValueError, match="R:kick-design"):
        mapping.ranked_price_of(no_readout)
