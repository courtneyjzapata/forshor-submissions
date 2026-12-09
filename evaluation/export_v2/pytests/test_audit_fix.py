"""Audit-fix of the rule-freeing integration (2026-12-08): three refusals that stood in the wrong place or had no name.

  * S1: the scratch negation beside another option is refused at verification by the `R:negation-*` id `negation_overlay.check_request` names for
    it (the same flags and order as the publisher), where it was the id-less sentence of the one-qubit-only rule (RULE-032).
  * S2: `.catalyticB2` beside `slicedAdd` in a PhaseTripleProduct file is refused by `R:sliced-ptp` at verification (it was the standalone-primitive
    sentence, with no id).
  * B3: a synthesis method beside `.catalyticB2` (or the `.uniform` leaf) is verified and published: the archive keys the pair as its own mixed T kind
    (`archive_policy.MIXED_T_KIND`). The one shape no route prices (the coherent reference run) is refused at publication by `R:primitive-synthesis`.

Every case runs the real source gate and `intake_v2.verify_submission` with ForShor's build, the STO mirror and the catalyst words stood in for
(the recorded documents of `data/`), as the price-level matrix does. No Lean runs.

    PYTHONPATH=. python -m pytest export_v2/pytests/test_audit_fix.py -q --runslow      (from evaluation/)
"""
from __future__ import annotations

import copy
import gzip
import json
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
EVAL, ROOT = HERE.parents[1], HERE.parents[2]
for p in (EVAL, ROOT, HERE, ROOT / "scripts" / "ci", EVAL / "starter" / "pack" / "harness"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import intake_v2  # noqa: E402
import policy_source as ps  # noqa: E402
import test_ptp_options as T  # noqa: E402
from export_v2 import evidence  # noqa: E402
from test_primitive_gate import receipts, template  # noqa: E402,F401  (fixtures)

DATA = HERE / "data"


def gz(name):
    d = json.loads(gzip.decompress((DATA / (name + ".json.gz")).read_bytes()))
    return d["document"] if isinstance(d, dict) and "document" in d and "bands" not in d else d


# ------------------------------------------------------------------------------------------------ the sources and their printed documents
_SRC = gzip.decompress((DATA / "leaf_prints/policy/S-X-none.Template.lean.gz").read_bytes()).decode()
_BODY = _SRC[_SRC.index("/-!"):_SRC.index("negation := .oneQubit") + len("negation := .oneQubit")]
_PFX = ("import ForShor.ShorVerification.Framework.ToomCookTable\nimport ForShor.ShorVerification.Framework.Policy\n"
        "import ForShor.ShorVerification.Submission.Decide\n")
_IMPORTS = {"hyb": "import ForShor.ShorVerification.Framework.ComparatorChoice\n",
            "b2": "import ForShor.ShorVerification.Framework.PrimitiveSynthesis\n",
            "leaf": "import ForShor.ShorVerification.Framework.PhaseLeaf\n",
            "design": "import ForShor.ShorVerification.Framework.FullRunDesign\n"}
_LINES = {"meas": "def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }\n",
          "hyb": "def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n",
          "b2": "def submittedPrimitive : Shor.PrimitiveSynthesis := .catalyticB2\n",
          "uni": "def submittedPhaseLeaf : Shor.PhaseLeaf := .uniform\n",
          "rot": "def submittedPhaseLeaf : Shor.PhaseLeaf := .rotations .fallback\n",
          "sliced": "def slicedAdd : Bool := true\n"}
_CE = "⟨25, 5, by decide, by decide, by decide⟩"
_FIELDS = {"synthesis=fb": "synthesis := some .fallback", "dataRot=fb": "dataRotations := some .fallback",
           "step2=fb": "step2 := some .fallback", "exponent=cata": f"exponent := some ⟨.catalytic, .approximate {_CE}⟩",
           "data=cat": "data := some ⟨.catalytic, .exact⟩",
           "step1=cat": "step1 := some (.catalytic ⟨1, 3, by decide, by decide, by decide⟩)"}
_METHOD = {"fb": "fallback"}
_BASE = {(True, True): "hybrid_e2e_B_measured", (True, False): "leaf_prints/policy/S-X-none", (False, False): "leaf_prints/policy/C-X-none",
         (False, True): "hybrid_e2e_A_coherent"}


def text_of(*, meas=False, hyb=False, b2=False, leaf=None, sliced=False, neg=False, design=()):
    need = {"hyb": hyb, "b2": b2, "leaf": leaf is not None, "design": bool(design)}
    imports = _PFX + "".join(_IMPORTS[k] for k in ("hyb", "b2", "leaf", "design") if need[k])
    body = _BODY.replace("negation := .oneQubit", "negation := .scratch") if neg else _BODY
    extra = (_LINES["meas"] if meas else "") + (_LINES["hyb"] if hyb else "") + (_LINES["b2"] if b2 else "") + (_LINES[leaf] if leaf else "")
    if design:
        extra += "def submittedFullRunDesign : Shor.FullRunDesign :=\n  { " + ", ".join(_FIELDS[d] for d in design) + " }\n"
    extra += _LINES["sliced"] if sliced else ""
    return f"{imports}\n{body}\n\n{extra}\nend PolicySubmission\n"


def doc_of(*, meas=False, hyb=False, b2=False, leaf=None, neg=False, design=(), sliced=False):   # the sliced line is the source's alone: Lean ignores it
    doc = copy.deepcopy(gz(_BASE[(meas, hyb)]))
    if b2 or leaf == "uni":
        doc["submitted_primitive"] = {"backend": "catalytic-b2", "schema": "forshor.primitive-selection/v1", "scope": "pp"}
    if leaf == "rot":
        doc["submitted_phase_leaf"] = {"form": "rotations", "method": "fallback", "schema": "forshor.phase-leaf/v1"}
    if design:
        qft, pp, syn = {}, {}, None
        for d in design:
            name, val = d.split("=")
            if name.startswith("step"):
                pp[name] = {"backend": "catalytic", "max_error": "1e-3"} if val == "cat" else {"backend": _METHOD[val]}
            elif name == "synthesis":
                syn = {"global": _METHOD[val]}
            elif name.endswith("Rot"):
                qft.setdefault(name[:-3], {})["rotation_backend"] = _METHOD[val]
            else:
                qft[name] = ({"backend": "catalytic", "target": "exact"} if val == "cat"
                             else {"backend": "catalytic", "target": "approximate", "max_error": "25e-5"})
        body = {"schema": "forshor.design-local/v1", "qft": qft}
        if pp:
            body["phase_product"] = pp
        if syn:
            body["synthesis"] = syn
        doc["submitted_full_run"] = {"schema": "forshor.full-run-selection/v1", "design": body}
    if neg:
        doc["negation"] = "scratch"
    return doc


@pytest.fixture
def verify(monkeypatch, receipts):  # noqa: F811
    """`verify(text, doc, readout=True)` -> the verification, or the `Refused` it raised. ForShor's build, the mirror and the catalyst words are stood in for."""
    mirror = {"harness": "check_banded_policy", "widths": "exact", "verdict": "accepted", "recordSha256": "b" * 64,
              "claim": "policy-algebra-and-exact-widths", "ran": {}}
    monkeypatch.setattr(evidence, "stomirror_from_envelope", lambda *a, **k: (mirror, None))
    monkeypatch.setattr(evidence.EvidenceStore, "stomirror", lambda self, *a, **k: (mirror, None))
    monkeypatch.setattr(evidence, "run_mirror", lambda *a, **k: {"record": {"verdict": "accepted"}})
    monkeypatch.setattr(intake_v2, "forshor_record", lambda eng, P, doc, pin: {
        "verified": True, "bandsAgree": True, "irPriceAgrees": True, "claim": evidence.FORSHOR_CLAIM, "forshorCommit": pin})
    prep = json.loads(gzip.decompress((DATA / "b2_preparation_template.json.gz").read_bytes()))
    monkeypatch.setattr(intake_v2, "b2_preparation_result", lambda P: copy.deepcopy(prep))

    def go(text, doc, readout=True):
        ps.validate(text)
        monkeypatch.setattr(intake_v2, "forshor_build", lambda *a, **k: copy.deepcopy(doc))
        tmp = Path(tempfile.mkdtemp())
        try:
            return intake_v2.verify_submission(None, lean_policy=text, login="audit", tree=tmp, workdir=tmp / "w", forshor_tree=tmp,
                                               qualify_readout=readout, log=lambda s: None)
        except intake_v2.Refused as error:
            return error
    return go


# ------------------------------------------------------------------------------------------------ S1
S1_CASES = [
    ("the semiclassical readout", dict(meas=True), "R:negation-readout"),
    ("the HRS comparator beside the readout", dict(meas=True, hyb=True), "R:negation-readout"),
    ("the HRS comparator, coherent", dict(hyb=True), "R:negation-hybrid"),
    ("catalyticB2", dict(b2=True), "R:negation-full-primitive"),
    ("the bit-sliced adder", dict(sliced=True), "R:negation-sliced"),
    ("a synthesis method", dict(design=("synthesis=fb",)), "R:negation-synthesis"),
    ("a QFT design", dict(design=("exponent=cata",)), "R:negation-design"),
]


@pytest.mark.slow
@pytest.mark.parametrize("what,options,rid", S1_CASES, ids=[c[0] for c in S1_CASES])
def test_s1_a_scratch_negation_beside_another_option_is_refused_by_its_negation_id(what, options, rid, verify):
    got = verify(text_of(neg=True, **options), doc_of(neg=True, **options))
    assert isinstance(got, intake_v2.Refused), f"{what}: not refused"
    assert str(got.reason).startswith(rid + ":"), str(got.reason)[:200]
    assert "boards price oneQubit only" not in str(got.reason)


@pytest.mark.slow
def test_s1_the_plain_scratch_policy_is_still_verified_and_an_unknown_negation_keeps_the_old_sentence(verify):
    assert isinstance(verify(text_of(neg=True), doc_of(neg=True), readout=False), dict)       # the plain scratch policy (priced, RULE-032)
    odd = doc_of()
    odd["negation"] = "halfQubit"
    got = verify(text_of(), odd, readout=False)
    assert isinstance(got, intake_v2.Refused) and "boards price oneQubit only" in str(got.reason)


# ------------------------------------------------------------------------------------------------ S2
@pytest.mark.slow
def test_s2_ptp_catalytic_b2_beside_the_sliced_adder_is_refused_by_name(verify, receipts, template, monkeypatch):  # noqa: F811
    sliced = "def slicedAdd : Bool := true\n"
    got = verify(T.ptp_source_of(template, T.B2_LINE, sliced), T.b2_doc(receipts))
    assert isinstance(got, intake_v2.Refused) and str(got.reason).startswith("R:sliced-ptp:"), str(getattr(got, "reason", got))[:200]
    assert "standalone primitive qualification" not in str(got.reason)
    # the controls: each option alone is verified
    prepared = T.preparation_of(receipts, T.policy_of(receipts))
    monkeypatch.setattr(intake_v2, "b2_preparation_result", lambda P: copy.deepcopy(prepared))
    assert isinstance(verify(T.ptp_source_of(template, T.B2_LINE), T.b2_doc(receipts)), dict)
    assert isinstance(verify(T.ptp_source_of(template, sliced), T.plain_doc(receipts), readout=False), dict)      # the sliced adder alone: the ordinary route


# ------------------------------------------------------------------------------------------------ B3
B3_CASES = [
    ("a global method", dict(b2=True, design=("synthesis=fb",))),
    ("a family's method", dict(b2=True, design=("dataRot=fb",))),
    ("a step's method", dict(b2=True, design=("step2=fb",))),
    ("the uniform leaf and a family's method", dict(leaf="uni", design=("dataRot=fb",))),
    ("a catalytic step and a global method", dict(b2=True, design=("step1=cat", "synthesis=fb"))),
]


@pytest.mark.slow
@pytest.mark.parametrize("what,options", B3_CASES, ids=[c[0] for c in B3_CASES])
def test_b3_catalytic_b2_beside_a_synthesis_method_is_verified(what, options, verify):
    got = verify(text_of(meas=True, **options), doc_of(meas=True, **options))
    assert isinstance(got, dict), f"{what}: refused: {getattr(got, 'reason', got)}"


@pytest.mark.slow
@pytest.mark.parametrize("options", [dict(b2=True), dict(b2=True, design=("data=cat",)), dict(b2=True, design=("step1=cat",)), dict(leaf="uni")],
                         ids=["b2 alone", "b2 and a family", "b2 and a catalytic step", "the uniform leaf"])
def test_b3_controls_catalytic_b2_without_a_method_is_still_verified(options, verify):
    assert isinstance(verify(text_of(meas=True, **options), doc_of(meas=True, **options)), dict)
