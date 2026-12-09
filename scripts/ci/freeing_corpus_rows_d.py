"""Freed-shape corpus, row group D: G1 G2 G3 H2 I1 I3 and the keep controls K-019 K-090 K-101 K-102 (WS-V S2a).

`TEXT_SHAPES` are Lean bodies crossed with boards x headers; `CALL_SHAPES` are calls into pure-Python layers below the gate (the
rows S1_gate marks "no gate refusal" H2 I1 I3 live there, and the gate rows' below-gate refusals too). See `freeing_corpus.py` for
the contract. Every shape was run at the base commit 3fb02c0 (`freeing_corpus.py show <id>`).

Layout of the text shapes. Every body is `<readout line>` (+ hybrid / leaf line) + a two-line `submittedFullRunDesign`. The readout
line is one line whatever it says (the semiclassical declaration, the explicit coherent default, or a comment standing for the
omitted coherent default), so a free shape and its twin (the same design beside the semiclassical readout, or the exponent-only
design) have the same number of lines at the same positions and their messages carry the same line numbers.

The main corpus already holds `fullrun/exponent-exponent-coherent`, `fullrun/exponent-exponent-and-data`,
`fullrun/exponent-exponent-beside-readout`, `comparator/hybrid-exponent-coherent`, `fullrun/synthesis-*`: none is repeated here.
"""
import copy
import json
import sys
from pathlib import Path

from freeing_corpus import CallShape, TextShape                      # noqa: F401
from source_gate_surface import _DESIGN, _MEASURED                    # the main corpus' own templates

ROOT = Path(__file__).resolve().parents[2]
EVAL = ROOT / "evaluation"
DATA = EVAL / "export_v2" / "pytests" / "data"
for _p in (EVAL / "starter" / "pack" / "harness",):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

HYBRID = 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
COHERENT = 'def submittedDesign : Shor.SubmissionDesign := { readout := .coherent }\n'      # the explicit default (one line)
OMITTED = '-- no submittedDesign: the coherent readout is the default\n'                      # the omitted default (one line)
CAT = '(.catalytic ⟨1, 3, by decide, by decide, by decide⟩)'
CEIL = '⟨25, 5, by decide, by decide, by decide⟩'
RS_EXACT = '⟨.rossSelinger, .exact⟩'
CAT_EXACT = '⟨.catalytic, .exact⟩'
RS_BAND = '⟨.rossSelinger, .approximate ⟨25, 5, by decide, by decide, by decide⟩⟩'


def design(fields, readout=OMITTED, hybrid=False, leaf=None):
    """readout line + (hybrid line) + (leaf line) + the full-run design: the layout every shape of this module shares."""
    return readout + (HYBRID if hybrid else '') + (f'def submittedPhaseLeaf : Shor.PhaseLeaf := {leaf}\n' if leaf else '') \
        + _DESIGN.format(fields)


def measured(fields, hybrid=False, leaf=None):
    return design(fields, _MEASURED, hybrid, leaf)


# the refusals the gate gives for each combination (the base text the freed regexes read)
_ONLY_SEMICLASSICAL = r"a full-run design is accepted only beside the semiclassical readout declaration"
_ONLY_EXPONENT = r"beside the coherent readout a full-run design chooses only the `exponent` QFT family"
_ROTATION_AXIS = r"names a per-family rotation backend \(`exponentRotations`\)"
_METHODS_ALONE = r"a full-run design holds synthesis methods alone"
_LEAF_SEMI = r"refused beside submittedPhaseLeaf on this readout \(Shor\.OptIn\.leafDeclaredSemiclassical"
_EXPONENT_MEASURED = r"names the `exponent` QFT family \(the semiclassical readout replaces that QFT by measured phases\)"

_G1_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here',
             "pricing": 'priced after this layer; not evaluated here'}
_G1_STEP_BLIND = {**_G1_BLIND, "site": 'decided by the site after this layer; not evaluated here'}
_G2_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here',
             "pricing": 'priced after this layer; not evaluated here'}
_G3_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": 'priced after this layer; not evaluated here'}

# ------------------------------------------------------------------------------------------------------------------ G1
TEXT_SHAPES = [
    # G1: families beside the coherent readout (the data, work and scratch families the semiclassical readout takes today)
    TextShape(id="G1/coherent-data-family", row="G1", role="free", body=design(f'data := some {RS_BAND}'),
              twin=measured(f'data := some {RS_BAND}'), freed=_ONLY_SEMICLASSICAL, blind_layers=_G1_BLIND,
              after="gate accepts: an approximate data QFT family beside the coherent readout (the exponent IQFT stays native)"),
    TextShape(id="G1/coherent-work-scratch-families", row="G1", role="free",
              body=design(f'work := some {CAT_EXACT}, scratch := some {RS_EXACT}', COHERENT),
              twin=measured(f'work := some {CAT_EXACT}, scratch := some {RS_EXACT}'), freed=_ONLY_SEMICLASSICAL, blind_layers=_G1_BLIND,
              after="gate accepts: a catalytic work family and a scratch family beside the explicit coherent default"),
    TextShape(id="G1/coherent-catalytic-step2", row="G1", role="free", body=design(f'step2 := some {CAT}'),
              twin=measured(f'step2 := some {CAT}'), freed=_ONLY_SEMICLASSICAL, blind_layers=_G1_STEP_BLIND,
              after="gate accepts: catalytic step 2 beside the coherent readout (priced on the coherent census by the G1 overlay)"),
    TextShape(id="G1/coherent-catalytic-step1-step5", row="G1", role="free",
              body=design(f'step1 := some {CAT}, step5 := some {CAT}', COHERENT),
              twin=measured(f'step1 := some {CAT}, step5 := some {CAT}'), freed=_ONLY_SEMICLASSICAL, blind_layers=_G1_STEP_BLIND,
              after="gate accepts: the two controlled catalytic steps beside the explicit coherent default"),
    TextShape(id="G1/coherent-exponent-and-work", row="G1", role="free",
              body=design(f'exponent := some {CAT_EXACT}, work := some {RS_EXACT}'),
              twin=design(f'exponent := some {CAT_EXACT}'), freed=_ONLY_EXPONENT, blind_layers=_G1_BLIND,
              after="gate accepts: the exponent family together with the work family beside the coherent readout"),
    TextShape(id="G1/coherent-exponent-and-catalytic-step", row="G1", role="free",
              body=design(f'exponent := some {CAT_EXACT}, step2 := some {CAT}', COHERENT),
              twin=design(f'exponent := some {CAT_EXACT}', COHERENT), freed=_ONLY_EXPONENT, blind_layers=_G1_STEP_BLIND,
              after="gate accepts: the exponent family with a catalytic step beside the coherent readout (one ledger holds both)"),
    TextShape(id="G1/coherent-exponent-and-three-families", row="G1", role="free",
              body=design(f'exponent := some {CAT_EXACT}, data := some {RS_EXACT}, work := some {RS_EXACT}, scratch := some {RS_EXACT}'),
              twin=design(f'exponent := some {CAT_EXACT}'), freed=_ONLY_EXPONENT, blind_layers=_G1_BLIND,
              after="gate accepts: all four QFT families beside the coherent readout"),
    TextShape(id="G1/coherent-hybrid-data-family", row="G1", role="free", body=design(f'data := some {RS_BAND}', hybrid=True),
              twin=measured(f'data := some {RS_BAND}', hybrid=True), freed=_ONLY_SEMICLASSICAL, blind_layers=_G1_BLIND,
              after="gate accepts: a data family beside the coherent readout and the HRS-PP-hybrid (hybrid part of G1)"),
    TextShape(id="G1/coherent-hybrid-exponent-and-comparator-family", row="G1", role="free",
              body=design(f'exponent := some {CAT_EXACT}, comparator := some {CAT_EXACT}', hybrid=True),
              twin=design(f'exponent := some {CAT_EXACT}', hybrid=True), freed=_ONLY_EXPONENT, blind_layers=_G1_BLIND,
              after="gate accepts: the exponent family and the catalytic comparator family beside the coherent hybrid"),
    # controls
    TextShape(id="G1/semiclassical-exponent-and-data", row="G1", role="keep",
              body=measured(f'exponent := some {CAT_EXACT}, data := some {RS_EXACT}'), freed=_EXPONENT_MEASURED,
              note="the exponent family beside the semiclassical readout stays refused (no exponent IQFT exists there); the gate names it before any other axis"),
    TextShape(id="G1/coherent-hybrid-scratch-family", row="G1", role="keep", body=design(f'scratch := some {RS_EXACT}', COHERENT, hybrid=True),
              freed=_ONLY_SEMICLASSICAL, blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here"},
              note="the hybrid has no scratch register (R:cmp-scratch-family): after the G1 gate edit this must still be refused, by Lean; the semiclassical twin is accepted by the GATE and refused by Lean"),
    # neighbours (accepted today)
    TextShape(id="G1/coherent-explicit-exponent-approximate", row="G1", role="neighbour",
              body=design(f'exponent := some {RS_BAND}', COHERENT), note="form 1 beside the explicit coherent default (admitted today, the twin family of the free shapes)"),
    TextShape(id="G1/coherent-hybrid-methods-only", row="G1", role="neighbour",
              body=design('synthesis := some .fallback, dataRotations := some .direct', hybrid=True),
              note="form 2: coherent readout + HRS-PP-hybrid + synthesis methods alone (admitted today)"),
    TextShape(id="G1/semiclassical-data-and-catalytic-step2", row="G1", role="neighbour", body=measured(f'data := some {RS_EXACT}, step2 := some {CAT}'),
              note="the same families and step beside the semiclassical readout (admitted today)"),

    # -------------------------------------------------------------------------------------------------------------- G2
    TextShape(id="G2/coherent-hybrid-exponent-rotations", row="G2", role="free",
              body=design('exponentRotations := some .fallback', hybrid=True), twin=design('dataRotations := some .fallback', hybrid=True),
              freed=_ROTATION_AXIS, blind_layers=_G2_BLIND,
              after="gate accepts: a synthesis method on the exponent IQFT's rotations beside the coherent hybrid (expected T)"),
    TextShape(id="G2/coherent-hybrid-global-and-exponent-rotations", row="G2", role="free",
              body=design('synthesis := some .direct, exponentRotations := some .mixedFallback', COHERENT, hybrid=True),
              twin=design('synthesis := some .direct, dataRotations := some .mixedFallback', COHERENT, hybrid=True),
              freed=_ROTATION_AXIS, blind_layers=_G2_BLIND,
              after="gate accepts: the global method with a different method on the exponent IQFT beside the coherent hybrid"),
    TextShape(id="G2/coherent-hybrid-exponent-family-and-global-method", row="G2", role="free",
              body=design(f'exponent := some {CAT_EXACT}, synthesis := some .fallback', hybrid=True),
              twin=design('synthesis := some .fallback', hybrid=True), freed=_ONLY_EXPONENT, blind_layers=_G2_BLIND,
              after="gate accepts: the exponent family together with a synthesis method beside the coherent hybrid"),
    TextShape(id="G2/coherent-hybrid-exponent-family-and-comparator-rotations", row="G2", role="free",
              body=design(f'exponent := some {RS_BAND}, comparatorRotations := some .direct', COHERENT, hybrid=True),
              twin=design('comparatorRotations := some .direct', COHERENT, hybrid=True), freed=_ONLY_EXPONENT, blind_layers=_G2_BLIND,
              after="gate accepts: an approximate exponent family and a comparator-rotation method beside the coherent hybrid"),
    TextShape(id="G2/coherent-reference-global-method", row="G2", role="free", body=design('synthesis := some .fallback'),
              twin=measured('synthesis := some .fallback'), freed=_ONLY_SEMICLASSICAL, blind_layers=_G2_BLIND,
              after="gate accepts: the global synthesis method on the coherent reference run (the method reaches the exponent IQFT)"),
    TextShape(id="G2/coherent-reference-data-work-rotations", row="G2", role="free",
              body=design('dataRotations := some .fallback, workRotations := some .direct', COHERENT),
              twin=measured('dataRotations := some .fallback, workRotations := some .direct'), freed=_ONLY_SEMICLASSICAL, blind_layers=_G2_BLIND,
              after="gate accepts: per-family methods on the coherent reference run"),
    TextShape(id="G2/coherent-reference-step-methods", row="G2", role="free",
              body=design('step1 := some .fallback, step5 := some .direct'), twin=measured('step1 := some .fallback, step5 := some .direct'),
              freed=_ONLY_SEMICLASSICAL, blind_layers=_G2_BLIND,
              after="gate accepts: step methods on the coherent reference run"),
    TextShape(id="G2/coherent-reference-exponent-rotations", row="G2", role="free",
              body=design('exponentRotations := some .fallback', COHERENT), twin=measured('scratchRotations := some .fallback'),
              freed=_ROTATION_AXIS, blind_layers=_G2_BLIND,
              note="twin differs in TWO elements (the coherent readout and the field name): no admitted reference design takes `exponentRotations`, so the closest admitted look-alike is the semiclassical `scratchRotations`",
              after="gate accepts: a synthesis method on the exponent IQFT of the coherent reference run"),
    # controls
    TextShape(id="G2/semiclassical-exponent-rotations-and-global", row="G2", role="keep",
              body=measured('synthesis := some .fallback, exponentRotations := some .direct'), freed=_ROTATION_AXIS,
              note="no exponent IQFT exists beside the semiclassical readout: `exponentRotations` stays refused (R:fallback-exponent)"),
    TextShape(id="G2/coherent-hybrid-scratch-rotations", row="G2", role="keep", body=design('scratchRotations := some .fallback', hybrid=True),
              freed=_METHODS_ALONE, blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here"},
              note="the hybrid has no scratch register, so no scratch rotation exists: the methods-alone field list keeps refusing it"),
    # neighbours
    TextShape(id="G2/coherent-hybrid-global-and-data-rotations", row="G2", role="neighbour",
              body=design('synthesis := some .mixedFallback, workRotations := some .fallback', COHERENT, hybrid=True),
              note="methods alone beside the coherent hybrid (admitted today)"),
    TextShape(id="G2/semiclassical-global-and-step-method", row="G2", role="neighbour", body=measured('synthesis := some .direct, step5 := some .fallback'),
              note="the same methods beside the semiclassical readout (admitted today)"),

    # -------------------------------------------------------------------------------------------------------------- G3
    TextShape(id="G3/coherent-rotations-leaf-and-data-family", row="G3", role="free",
              body=design(f'data := some {RS_EXACT}', leaf='.rotations .fallback'), twin=measured(f'data := some {RS_EXACT}', leaf='.rotations .fallback'),
              freed=_LEAF_SEMI, blind_layers=_G3_BLIND,
              after="gate accepts: a fallback rotations leaf with a data family beside the coherent readout"),
    TextShape(id="G3/coherent-cma-leaf-and-catalytic-step2", row="G3", role="free",
              body=design(f'step2 := some {CAT}', leaf=f'.cma {CEIL} (some 24)'),
              twin=measured(f'step2 := some {CAT}', leaf=f'.cma {CEIL} (some 24)'), freed=_LEAF_SEMI, blind_layers={**_G3_BLIND, "site": 'decided by the site after this layer; not evaluated here'},
              after="gate accepts: a cma leaf with a catalytic step (the step overrides the leaf on its own sites) beside the coherent readout"),
    TextShape(id="G3/coherent-explicit-cma-leaf-and-work-family", row="G3", role="free",
              body=design(f'work := some {CAT_EXACT}', COHERENT, leaf=f'.cma {CEIL}'), twin=measured(f'work := some {CAT_EXACT}', leaf=f'.cma {CEIL}'),
              freed=_LEAF_SEMI, blind_layers=_G3_BLIND,
              after="gate accepts: a cma leaf with a catalytic work family beside the explicit coherent default"),
    TextShape(id="G3/coherent-mixed-leaf-and-global-method", row="G3", role="free",
              body=design('synthesis := some .fallback', leaf='.rotations .mixedFallback'),
              twin=measured('synthesis := some .fallback', leaf='.rotations .mixedFallback'), freed=_LEAF_SEMI,
              blind_layers={**_G3_BLIND, "lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here"},
              after="gate accepts: a mixed-fallback leaf with the global method beside the coherent readout"),
    # controls
    TextShape(id="G3/coherent-cma-leaf-and-topology-design", row="G3", role="keep",
              body=design('multiplier := .quotientStream', leaf=f'.cma {CEIL} (some 24)'), freed=r"R:leaf-design",
              note="a leaf beside a multiplier topology stays refused (Lean's leafAttestable, R:leaf-design): not a readout rule"),
    TextShape(id="G3/semiclassical-exponent-and-leaf", row="G3", role="keep",
              body=measured(f'exponent := some {CAT_EXACT}', leaf='.rotations .direct'), freed=_EXPONENT_MEASURED,
              note="the exponent family beside the semiclassical readout stays refused with or without a leaf"),
    # neighbours
    TextShape(id="G3/coherent-leaf-alone", row="G3", role="neighbour", body=design('', leaf='.rotations .fallback').replace(_DESIGN.format(''), ''),
              note="the leaf alone is accepted on the coherent readout (Lean: the leaf alone takes either readout)"),
    TextShape(id="G3/coherent-exponent-and-leaf", row="G3", role="neighbour",
              body=design(f'exponent := some {CAT_EXACT}', leaf='.rotations .direct'), note="form 1 beside a leaf (admitted today)"),
    TextShape(id="G3/coherent-hybrid-methods-and-leaf", row="G3", role="neighbour",
              body=design('synthesis := some .fallback', hybrid=True, leaf=f'.cma {CEIL} (some 24)'), note="form 2 beside a cma leaf (admitted today)"),

    # ------------------------------------------------------------------------------------------------------------ K-090
    # RULE-090: the semiclassical readout is read only in its shipped forms; any other spelling is not a readout declaration, so the
    # design beside it is refused (syntax rule, not a combination rule). The twin forms (`_root_.Shor`, the `where` form) are admitted.
    TextShape(id="K-090/private-semiclassical-readout", row="K-090", role="keep",
              body='private def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }\n' + _DESIGN.format(f'data := some {RS_EXACT}'),
              freed=r"submittedDesign is not accepted as written",
              note="a modifier before the readout declaration: not the shipped form (RULE-090); keeps refusing"),
    TextShape(id="K-090/untyped-semiclassical-readout", row="K-090", role="keep",
              body='def submittedDesign := { readout := .semiclassical }\n' + _DESIGN.format(f'data := some {RS_EXACT}'),
              freed=r"submittedDesign is not accepted as written", note="no type ascription: not the shipped form"),
    TextShape(id="K-090/continued-semiclassical-readout", row="K-090", role="keep",
              body='def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }\n  |> id\n' + _DESIGN.format(f'data := some {RS_EXACT}'),
              freed=r"submittedDesign is not accepted as written", note="a continuation line after the declaration: not the shipped form"),
    TextShape(id="K-090/semiclassical-readout-with-extra-field", row="K-090", role="keep",
              body='def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical, x := 1 }\n' + _DESIGN.format(f'data := some {RS_EXACT}'),
              freed=r"submittedDesign is not accepted as written", note="an extra record field: not the shipped form"),
    TextShape(id="K-090/root-qualified-semiclassical-readout", row="K-090", role="neighbour",
              body='def submittedDesign : _root_.Shor.SubmissionDesign := { readout := .semiclassical }\n' + _DESIGN.format(f'data := some {RS_EXACT}'),
              note="the `_root_.Shor` spelling is a shipped form (admitted today)"),
    TextShape(id="K-090/where-form-semiclassical-readout", row="K-090", role="neighbour",
              body='def submittedDesign : Shor.SubmissionDesign where\n  readout := .semiclassical\n' + _DESIGN.format(f'data := some {RS_EXACT}'),
              note="the `where` form is a shipped form (admitted today)"),

    # ----------------------------------------------------------------------------------------------------------- K-101
    # RULE-101: the exponent family beside the semiclassical readout (no exponent IQFT exists): semantic, stays refused.
    TextShape(id="K-101/semiclassical-exponent-approximate", row="K-101", role="keep", body=measured(f'exponent := some {RS_BAND}'),
              freed=_EXPONENT_MEASURED, note="an approximate exponent family beside the semiclassical readout"),
    TextShape(id="K-101/semiclassical-where-form-exponent", row="K-101", role="keep",
              body='def submittedDesign : Shor.SubmissionDesign where\n  readout := .semiclassical\n' + _DESIGN.format(f'exponent := some {CAT_EXACT}'),
              freed=_EXPONENT_MEASURED, note="the `where` form of the readout does not change the rule"),
    TextShape(id="K-101/semiclassical-hybrid-exponent", row="K-101", role="keep", body=measured(f'exponent := some {CAT_EXACT}', hybrid=True),
              freed=_EXPONENT_MEASURED, note="beside the semiclassical readout and the hybrid"),
    TextShape(id="K-101/semiclassical-exponent-rs-exact", row="K-101", role="keep", body=measured(f'exponent := some {RS_EXACT}'),
              freed=_EXPONENT_MEASURED, note="even the default choice names a QFT that the semiclassical readout removes"),
    TextShape(id="K-101/coherent-exponent-alone-approximate", row="K-101", role="neighbour", body=design(f'exponent := some {RS_BAND}'),
              note="the same family beside the coherent readout (admitted today)"),

    # ----------------------------------------------------------------------------------------------------------- K-102
    # RULE-102: `exponentRotations` beside the semiclassical readout (nothing to synthesise): semantic, stays refused.
    TextShape(id="K-102/semiclassical-exponent-rotations-fallback", row="K-102", role="keep", body=measured('exponentRotations := some .fallback'),
              freed=_ROTATION_AXIS, note="a method on a QFT that the semiclassical readout does not have"),
    TextShape(id="K-102/semiclassical-hybrid-exponent-rotations", row="K-102", role="keep",
              body=measured('exponentRotations := some .mixedFallback', hybrid=True), freed=_ROTATION_AXIS,
              note="beside the semiclassical readout and the hybrid"),
    TextShape(id="K-102/semiclassical-data-and-exponent-rotations", row="K-102", role="keep",
              body=measured('dataRotations := some .fallback, exponentRotations := some .direct'), freed=_ROTATION_AXIS,
              note="one admitted rotation field does not carry the refused one"),
    TextShape(id="K-102/semiclassical-where-form-exponent-rotations", row="K-102", role="keep",
              body='def submittedDesign : Shor.SubmissionDesign where\n  readout := .semiclassical\n' + _DESIGN.format('exponentRotations := some .direct'),
              freed=_ROTATION_AXIS, note="the `where` form of the readout does not change the rule"),
    TextShape(id="K-102/semiclassical-data-rotations", row="K-102", role="neighbour", body=measured('dataRotations := some .fallback'),
              note="the same field family on an existing site (admitted today)"),
]

# ===================================================================================================== call-shape builders
_RS_E = {"backend": "ross_selinger", "target": "exact"}
_CAT_E = {"backend": "catalytic", "target": "exact"}
_CAT_A = {"backend": "catalytic", "target": "exact"}
_BAND_A = {"backend": "ross_selinger", "target": "approximate", "max_error": "1e-4"}
_STEP = {"backend": "catalytic", "max_error": "1e-3"}


def _dropin():
    return json.loads((EVAL / "starter" / "pack" / "examples" / "forshor_dropin.policy.json").read_text())


def _selection(**body):
    return {"schema": "forshor.full-run-selection/v1", "design": {"schema": "forshor.design-local/v1", **body}}


def _coherent_doc(selection=None):
    doc = {**_dropin(), "schema": "forshor.policy-submission/v1", "submitted_readout": "coherent"}
    if selection is not None:
        doc["submitted_full_run"] = selection
    return doc


def _measured_doc(selection=None):
    doc = {**_dropin(), "schema": "forshor.policy-submission-semiclassical/v1", "submitted_readout": "semiclassical"}
    if selection is not None:
        doc["submitted_full_run"] = selection
    return doc


def _hybrid_doc(selection=None, readout="coherent"):
    doc = {**_dropin(), "schema": "forshor.policy-submission/v1" if readout == "coherent" else "forshor.policy-submission-semiclassical/v1",
           "submitted_comparator": "HRS-PP-hybrid", "submitted_readout": readout, "hybrid": {"schema": "forshor.hybrid/v1", "provider": "balanced"}}
    if selection is not None:
        doc["submitted_full_run"] = selection
    return doc


def _intake():
    import intake_v2
    return intake_v2


def _route_gate(doc):
    return lambda: _intake().readout_route_gate(doc)


_CACHE = {}


def _hybrid_bound(readout):
    """`hybrid_census.port_binding` of standardPolicy 2 (about 2.5 s; cached for the process)."""
    if readout not in _CACHE:
        import _hybrid_support as S
        from export_v2 import hybrid_census as hc
        _CACHE[readout] = hc.port_binding(S.lp_of(S.sp2("exact")), readout=readout)
    return _CACHE[readout]


def _check_hybrid_design(design_, readout):
    def go():
        from export_v2 import comparator_overlay as co
        return co.check_design(design_, readout, _hybrid_bound(readout))
    return go


def _reference_project(design_):
    def go():
        import _hybrid_support as S
        from export_v2 import qft_overlay
        return qft_overlay.project(S.sp2("exact"), S.coherent_of("sp2"), design_)
    return go


def _split(selection_, hybrid):
    def go():
        from export_v2 import fallback_overlay
        return fallback_overlay.split_rotations(selection_, hybrid=hybrid)
    return go


_ONLY_EXPONENT_EXPORT = r"the one design offered is the `exponent` QFT family alone"
_BLIND_G1_CALL = {"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here',
                  "pricing": 'priced after this layer; not evaluated here'}
_BLIND_G2_CALL = {"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here',
                  "pricing": 'priced after this layer; not evaluated here'}

CALL_SHAPES = [
    # ------------------------------------------------------------------------------------------------ G1 below the gate
    CallShape(id="G1/intake-coherent-data-family", row="G1", role="free", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc(_selection(qft={"data": _BAND_A}))), freed=_ONLY_EXPONENT_EXPORT, blind_layers=_BLIND_G1_CALL,
              after="the export gate admits a data family beside the coherent readout"),
    CallShape(id="G1/intake-coherent-exponent-and-work", row="G1", role="free", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc(_selection(qft={"exponent": _CAT_E, "work": _RS_E}))), freed=_ONLY_EXPONENT_EXPORT,
              blind_layers=_BLIND_G1_CALL, after="the export gate admits the exponent family with the work family"),
    CallShape(id="G1/intake-coherent-catalytic-step", row="G1", role="free", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc(_selection(phase_product={"step2": _STEP}))), freed=_ONLY_EXPONENT_EXPORT,
              blind_layers=_BLIND_G1_CALL, after="the export gate admits a catalytic step beside the coherent readout"),
    CallShape(id="G1/intake-coherent-exponent-and-catalytic-step", row="G1", role="free", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc(_selection(qft={"exponent": _CAT_E}, phase_product={"step2": _STEP}))),
              freed=_ONLY_EXPONENT_EXPORT, blind_layers=_BLIND_G1_CALL, after="the export gate admits the exponent family with a catalytic step"),
    CallShape(id="G1/intake-hybrid-coherent-exponent-and-data", row="G1", role="free", subject="intake_v2.compiled_comparator", layer="intake",
              run=lambda: _intake().compiled_comparator(_hybrid_doc(_selection(qft={"exponent": _CAT_E, "data": _RS_E}))),
              freed=_ONLY_EXPONENT_EXPORT, blind_layers=_BLIND_G1_CALL, after="the hybrid binding hands the exponent and data families to the overlay"),
    CallShape(id="G1/intake-hybrid-coherent-comparator-family", row="G1", role="free", subject="intake_v2.compiled_comparator", layer="intake",
              run=lambda: _intake().compiled_comparator(_hybrid_doc(_selection(qft={"comparator": _CAT_E}))),
              freed=_ONLY_EXPONENT_EXPORT, blind_layers=_BLIND_G1_CALL, after="the hybrid binding hands the catalytic comparator family to the overlay"),
    CallShape(id="G1/overlay-hybrid-coherent-data-family", row="G1", role="free", subject="comparator_overlay.check_design", layer="overlay",
              run=_check_hybrid_design({"data": _BAND_A}, "coherent"), freed=r"R:semiclassical",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="check_design admits a data family on the coherent hybrid (an in-place edit moves comparator_overlay.rule_fingerprint)"),
    CallShape(id="G1/overlay-hybrid-coherent-exponent-and-data", row="G1", role="free", subject="comparator_overlay.check_design", layer="overlay",
              run=_check_hybrid_design({"exponent": _CAT_E, "data": _BAND_A}, "coherent"), freed=r"R:semiclassical",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="check_design admits the exponent family beside a data family on the coherent hybrid"),
    CallShape(id="G1/overlay-reference-coherent-catalytic-step", row="G1", role="free", subject="qft_overlay.project", layer="overlay",
              run=_reference_project({"step2": _STEP}), freed=r"priced beside the semiclassical readout only",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="the coherent reference run prices a catalytic step (through the new coherent_design_overlay)"),
    CallShape(id="G1/overlay-reference-coherent-exponent-and-step", row="G1", role="free", subject="qft_overlay.project", layer="overlay",
              run=_reference_project({"exponent": _CAT_E, "step2": _STEP}), freed=r"priced beside the semiclassical readout only",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="the coherent reference run prices the exponent family with a catalytic step"),
    CallShape(id="G1/intake-coherent-profile-selection", row="G1", role="keep", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc({"schema": "forshor.full-run-selection/v1", "profile": "quotient-exact"})), freed=_ONLY_EXPONENT_EXPORT,
              note="a qualified profile selects a multiplier topology that has no circuit: stays refused beside the coherent readout"),
    CallShape(id="G1/overlay-hybrid-coherent-scratch-family", row="G1", role="keep", subject="comparator_overlay.check_design", layer="overlay",
              run=_check_hybrid_design({"scratch": _RS_E}, "coherent"), freed=r"R:cmp-scratch-family",
              note="the hybrid has no scratch register: refused before any collapse, every value included"),
    CallShape(id="G1/intake-coherent-exponent-printed", row="G1", role="neighbour", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc(_selection(qft={"exponent": _CAT_E}))), note="the exact shape ForShor prints for form 1 (admitted today)"),
    CallShape(id="G1/overlay-hybrid-coherent-exponent-alone", row="G1", role="neighbour", subject="comparator_overlay.check_design", layer="overlay",
              run=_check_hybrid_design({"exponent": _CAT_E}, "coherent"), note="form 1 on the coherent hybrid (admitted today)"),
    CallShape(id="G1/overlay-reference-coherent-exponent-alone", row="G1", role="neighbour", subject="qft_overlay.project", layer="overlay",
              run=_reference_project({"exponent": _CAT_E}), note="form 1 on the coherent reference run, priced (admitted today)"),

    # ------------------------------------------------------------------------------------------------ G2 below the gate
    CallShape(id="G2/split-exponent-rotations-hybrid", row="G2", role="free", subject="fallback_overlay.split_rotations", layer="overlay",
              run=_split(_selection(qft={"exponent": {"rotation_backend": "fallback"}}), True), freed=r"R:fallback-exponent",
              blind_layers=_BLIND_G2_CALL,
              note="split_rotations has no readout argument: the semiclassical refusal of the same selection is K-102/intake-semiclassical-exponent-rotations (a different function)",
              after="the exponent family takes a method on a coherent route; the exponent site's rotations are the IQFT census"),
    CallShape(id="G2/split-exponent-rotations-reference", row="G2", role="free", subject="fallback_overlay.split_rotations", layer="overlay",
              run=_split(_selection(qft={"exponent": {"rotation_backend": "mixed_fallback"}}), False), freed=r"R:fallback-exponent",
              blind_layers=_BLIND_G2_CALL, after="the same on the coherent reference run"),
    CallShape(id="G2/intake-coherent-hybrid-exponent-rotations", row="G2", role="free", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_hybrid_doc(_selection(qft={"exponent": {"rotation_backend": "fallback"}}))), freed=r"R:fallback-exponent",
              blind_layers=_BLIND_G2_CALL, after="the export gate admits `exponentRotations` beside the coherent hybrid"),
    CallShape(id="G2/intake-coherent-hybrid-exponent-family-and-method", row="G2", role="free", subject="intake_v2.check_coherent_hybrid_methods",
              layer="intake", run=lambda: _intake().check_coherent_hybrid_methods(_hybrid_doc(_selection(qft={"exponent": _CAT_E}, synthesis={"global": "fallback"}))),
              freed=r"holds synthesis methods alone", blind_layers=_BLIND_G2_CALL,
              after="check_coherent_hybrid_methods admits the exponent family beside a method"),
    CallShape(id="G2/intake-coherent-reference-global-method", row="G2", role="free", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc(_selection(synthesis={"global": "fallback"}))), freed=_ONLY_EXPONENT_EXPORT,
              blind_layers=_BLIND_G2_CALL, after="the export gate admits a global method on the coherent reference run"),
    CallShape(id="G2/intake-coherent-reference-data-rotations", row="G2", role="free", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc(_selection(qft={"data": {"rotation_backend": "direct"}}))), freed=_ONLY_EXPONENT_EXPORT,
              blind_layers=_BLIND_G2_CALL, after="the export gate admits a family method on the coherent reference run"),
    CallShape(id="G2/intake-coherent-reference-exponent-rotations", row="G2", role="free", subject="intake_v2.readout_route_gate", layer="intake",
              run=_route_gate(_coherent_doc(_selection(qft={"exponent": {"rotation_backend": "fallback"}}))),
              freed=r"the design's `exponent` family is not a QFT choice ForShor prints", blind_layers=_BLIND_G2_CALL,
              note="refused as a malformed QFT choice (the family value carries only a rotation backend)",
              after="the export gate admits a method on the exponent family of the coherent reference run"),
    CallShape(id="K-102/intake-semiclassical-exponent-rotations", row="K-102", role="keep", subject="intake_v2.compiled_full_run", layer="intake",
              run=lambda: _intake().compiled_full_run(_measured_doc(_selection(qft={"exponent": {"rotation_backend": "fallback"}})), measured=True),
              freed=r"R:fallback-exponent", note="no exponent QFT exists beside the semiclassical readout: stays refused"),
    CallShape(id="G2/split-scratch-rotations-hybrid", row="G2", role="keep", subject="fallback_overlay.split_rotations", layer="overlay",
              run=_split(_selection(qft={"scratch": {"rotation_backend": "fallback"}}), True), freed=r"R:cmp-scratch-family",
              note="the hybrid has no scratch register on either readout"),
    CallShape(id="G2/intake-coherent-hybrid-global-method", row="G2", role="neighbour", subject="intake_v2.check_coherent_hybrid_methods", layer="intake",
              run=lambda: _intake().check_coherent_hybrid_methods(_hybrid_doc(_selection(synthesis={"global": "mixed_fallback"}))),
              note="methods alone beside the coherent hybrid (admitted today)"),
    CallShape(id="G2/split-data-rotations-reference", row="G2", role="neighbour", subject="fallback_overlay.split_rotations", layer="overlay",
              run=_split(_selection(qft={"data": {"rotation_backend": "fallback"}}), False), note="a family method on an existing site (admitted today)"),

    # ------------------------------------------------------------------------------------------ K-101 / K-019 below the gate
    CallShape(id="K-101/overlay-measured-hybrid-exponent", row="K-101", role="keep", subject="comparator_overlay.check_design", layer="overlay",
              run=_check_hybrid_design({"exponent": _CAT_E}, "measured"), freed=r"R:exponent-measured",
              note="the exponent family beside the semiclassical readout, at the hybrid overlay"),
    CallShape(id="K-101/intake-measured-exponent", row="K-101", role="keep", subject="intake_v2.compiled_full_run", layer="intake",
              run=lambda: _intake().compiled_full_run(_measured_doc(_selection(qft={"exponent": _CAT_E})), measured=True),
              freed=r"cannot be priced under a semiclassical readout", note="the measured converter refuses the exponent family by name"),
    CallShape(id="K-019/archive-second-design-same-readout", row="K-019", role="keep", subject="archive_policy.plan_readout_variant", layer="archive",
              run=lambda: _plan(_entry(readout="semiclassical", boards=["pp", "full"], design={"data": {"backend": "ross_selinger", "target": "approximate", "max_error": "1e-6"}}),
                                readout="semiclassical", design={"data": {"backend": "catalytic", "target": "exact"}}),
              freed=r"refused by the full-board readout rule", needs_engine=False,
              note="RULE-019: one full-board design per readout per participant per policy; the publisher keys the same way (EXTERNAL, owner decides)"),
    CallShape(id="K-019/archive-coherent-exponent-after-plain-coherent", row="K-019", role="keep", subject="archive_policy.plan_readout_variant", layer="archive",
              run=lambda: _plan(_entry(), readout="coherent", design={"exponent": {"backend": "catalytic", "target": "exact"}}),
              freed=r"refused by the full-board readout rule", needs_engine=False,
              note="a coherent design after the participant's plain coherent entry is a second same-readout full-board result"),
    CallShape(id="K-019/archive-exact-repeat", row="K-019", role="keep", subject="archive_policy.plan_readout_variant", layer="archive",
              run=lambda: _plan(_entry(readout="semiclassical", boards=["pp", "full"]), readout="semiclassical"),
              freed=r"refused by the readout variant planner", needs_engine=False, note="the same result again is a repeat"),
    CallShape(id="K-019/archive-other-readout", row="K-019", role="neighbour", subject="archive_policy.plan_readout_variant", layer="archive",
              run=lambda: _plan(_entry(readout="semiclassical", boards=["pp", "full"]), readout="coherent"), needs_engine=False,
              note="the other readout is a full-only variant of the earlier entry (accepted today)"),
    CallShape(id="K-019/archive-other-participant", row="K-019", role="neighbour", subject="archive_policy.plan_readout_variant", layer="archive",
              run=lambda: _plan(_entry(readout="semiclassical", boards=["pp", "full"]), readout="semiclassical", login="other"), needs_engine=False,
              note="another participant's same-readout entry is only identified (accepted today)"),
]


def _entry(**extra):
    return {"policies": [{"policy_id": "ef" * 20, "digest": "d" * 16, "mode": "PhaseProduct",
                          "source": {"pr_number": 1, "github_login": "tester", "created_at": "2026-11-08T10:00:00Z"}, **extra}]}


def _plan(index, login="tester", **kw):
    import archive_policy as ap
    return ap.plan_readout_variant(index, digest="d" * 16, login=login, head_sha="ab" * 20, published_ids={"ef" * 20}, **kw)


# ============================================================================================================== H2 (no gate refusal)
def _inputs(shapes=None):
    """pp_cma's own test inputs: the board's census at rotationFraction 1/2, delta 1/100 (copied from test_pp_cma._inputs)."""
    from fractions import Fraction
    shapes = shapes or {(10, 10): 5625}
    return {"shapes": shapes, "rotationFraction": Fraction(1, 2), "deltaExact": Fraction(1, 100), "TBase": 16375488,
            "rotations": sum((a + b) * m for (a, b), m in shapes.items()),
            "leafCosts": {s: (1600 * (s[0] * s[1]) // 100, 1824 * (s[0] * s[1]) // 100) for s in shapes}, "liveBase": 4096,
            "paths": [{"tablePeak": 712, "parentExtra": 110, "leafProducts": 2 * s[0], "leafHold": 4 * s[0] + 1} for s in shapes],
            "rate": lambda m, eps: 100.0, "prepT": lambda W, prep: 50.0 * (W - 3) + 1}


def _step_choose(ceiling, shapes=None):
    """`phase_overlay._choose`: the catalytic STEP's (W, G) choice on the step grid (W 32..64, G in [n_max - 12, n_max]) over the
    worst-angle totals of `shapes`; a minimum on the grid's edge is refused."""
    def go():
        from export_v2 import phase_overlay as po, pp_cma
        shapes_ = shapes or {(10, 10): 5625}
        n_max = max(a + b for a, b in shapes_)
        grid = po.default_grid(n_max)
        return po._choose("step2", pp_cma.worst_totals(shapes_, grid), pp_cma._fraction_allowance(ceiling), ceiling, grid)
    return go


def _shapes_worst(ceiling, w_range=None):
    def go():
        from export_v2 import pp_cma
        return pp_cma.choose_shapes_worst({(10, 10): 100, (30, 30): 2}, ceiling, ceiling, w_range=w_range)
    return go


def _leaf_price(ceiling, w_range=None, max_leaf_bits=None):
    def go():
        from export_v2 import pp_cma
        kw = {} if w_range is None else {"w_range": w_range}
        return pp_cma.price_from_inputs(_inputs(), ceiling, max_leaf_bits, "ross_selinger", **kw)
    return go


_H2_BLIND = {"pricing": 'priced after this layer; not evaluated here'}
_LOWER_W = r"cheapest \(W, G\) = \(32, \d+\)"
_UPPER_W = r"cheapest \(W, G\) = \(64, \d+\)"
CALL_SHAPES += [
    CallShape(id="H2/step-grid-lower-edge-1e-3", row="H2", role="free", subject="phase_overlay._choose", layer="overlay",
              run=_step_choose("1e-3"), freed=_LOWER_W, blind_layers=_H2_BLIND,
              note="the wide-grid answer is (30, 14) (pp_cma board grid); the step grid refuses it as W = 32",
              after="the lower edge W >= 4, G >= 0 is searched and the interior optimum is priced"),
    CallShape(id="H2/step-grid-lower-edge-4e-3", row="H2", role="free", subject="phase_overlay._choose", layer="overlay",
              run=_step_choose("4e-3"), freed=_LOWER_W, blind_layers=_H2_BLIND,
              after="as above for a looser allowance (wide-grid optimum W = 28)"),
    CallShape(id="H2/step-grid-lower-edge-few-wide-leaves", row="H2", role="free", subject="phase_overlay._choose", layer="overlay",
              run=_step_choose("2e-3", {(30, 30): 40}), freed=_LOWER_W, blind_layers=_H2_BLIND,
              after="a small census of wide leaves (a small maxLeafBits cutoff) has its cheapest width below 32"),
    CallShape(id="H2/per-shape-lower-edge", row="H2", role="free", subject="pp_cma.choose_shapes_worst", layer="overlay",
              run=_shapes_worst("1e-3", (32, 64)), freed=r"cheapest worst-case W = 32 within", blind_layers=_H2_BLIND,
              note="shape_plan's per-shape rule on the step grid (a shared W, each shape its own G_s); wide-grid answer (24, (14, 51))",
              after="the per-shape search is extended to W >= 4 and G_s >= 0"),
    CallShape(id="H2/leaf-on-step-grid-lower-edge-1e-3", row="H2", role="free", subject="pp_cma.price_from_inputs", layer="overlay",
              run=_leaf_price("1e-3", (32, 64)), freed=_LOWER_W.replace(r"cheapest \(W, G\)", r"cheapest worst-case \(W, G\)"), blind_layers=_H2_BLIND,
              note="a leaf that prices exactly as the explicit catalytic step shares the step grid (full_leaf_overlay.py:239); the board's own grid answers (30, G 14)",
              after="the shared step-grid wrapper searches the lower side for the leaf as for the step"),
    CallShape(id="H2/leaf-on-step-grid-lower-edge-per-shape", row="H2", role="free", subject="pp_cma.price_from_inputs", layer="overlay",
              run=_leaf_price("1e-3", (32, 64), 24), freed=r"cheapest worst-case W = 32 within", blind_layers=_H2_BLIND,
              after="as above with a maxLeafBits cutoff (the per-shape rule)"),
    CallShape(id="H2/step-grid-upper-edge", row="H2", role="keep", subject="phase_overlay._choose", layer="overlay",
              run=_step_choose("5e-14"), freed=_UPPER_W, note="the upper edge W = 64 stays refused (raising it changes f_top and every committed digest)"),
    CallShape(id="H2/per-shape-upper-edge", row="H2", role="keep", subject="pp_cma.choose_shapes_worst", layer="overlay",
              run=_shapes_worst("1e-15", (32, 64)), freed=r"cheapest worst-case W = 64 within", note="the per-shape upper edge stays refused"),
    CallShape(id="H2/board-leaf-upper-edge", row="H2", role="keep", subject="pp_cma.price_from_inputs", layer="overlay",
              run=_leaf_price("5e-14"), freed=r"cheapest worst-case \(W, G\) = \(64, \d+\)",
              note="RULE-143: the PhaseProduct board's own grid (W 4..64) refuses its upper edge; this module's scope keeps it"),
    CallShape(id="H2/step-grid-no-allowance", row="H2", role="keep", subject="phase_overlay._choose", layer="overlay",
              run=_step_choose("1e-16"), freed=r"no gradient width W in \[32, 64\]",
              note="no width fits the allowance at all (a different refusal, R:cma-allowance's class): not an edge"),
    CallShape(id="H2/step-grid-interior", row="H2", role="neighbour", subject="phase_overlay._choose", layer="overlay",
              run=_step_choose("1e-6"), note="an interior optimum on the step grid, (40, 14), priced today"),
    CallShape(id="H2/board-leaf-lower-floor", row="H2", role="neighbour", subject="pp_cma.price_from_inputs", layer="overlay",
              run=_leaf_price("1e-3"), note="the PhaseProduct board's grid takes W = 4 and G = 0 as floors: the same leaf prices today (W 30)"),
]


# ============================================================================================================== I1 (no gate refusal)
def _build_stub(doc, namespace):
    """`intake_v2.policy_from_lean` with ForShor's build replaced by `doc` (the pattern of test_intake_explicit_defaults)."""
    def go():
        intake_v2 = _intake()
        from export_v2 import engine
        original = intake_v2.forshor_build
        intake_v2.forshor_build = lambda tree, text, workdir, timeout=7200, kind="pp", **kw: doc
        try:
            text = (f"import ForShor.ShorVerification.Framework.Policy\nnamespace {namespace}\ndef points := #[1, 2, 3]\nend {namespace}\n")
            return intake_v2.policy_from_lean(engine.load(), text, Path("/nonexistent"), Path("/nonexistent"))
        finally:
            intake_v2.forshor_build = original
    return go


def _ptp_doc():
    return json.loads((DATA / "ptp_printed_k4.json").read_text())


def _with(doc, **changes):
    out = copy.deepcopy(doc)
    out.update(changes)
    return out


def _tree_check(board_name, **options):
    def go():
        from tree_route import board
        from tree_route import starter as tree_starter
        raw = dict(tree_starter.EXAMPLES["mixed"](), **options)
        return board.check(raw, board_name)
    return go


def _tree_options(**options):
    def go():
        from export_v2 import tree_overlay
        from tree_route import starter as tree_starter
        return tree_overlay._require_board_options(dict(tree_starter.EXAMPLES["mixed"](), **options))
    return go


def _json_options(**keys):
    def go():
        import policy_options
        return policy_options.check_table_options({"bands": [], **keys})
    return go


def _readout_bind(**changes):
    def go():
        import gzip
        from export_v2 import engine, readout_overlay
        from intake_v2 import policy_from_document
        fixture = json.loads(gzip.decompress((DATA / "readout_submitted_931bbf1.json.gz").read_bytes()))
        document = copy.deepcopy(fixture["document"])
        document.update(changes)
        policy = policy_from_document(engine.load(), fixture["document"])
        return readout_overlay.bind_compiled_readout(policy, document, verifier_pin=readout_overlay.VERIFIER_PIN,
                                                     lean_source=fixture["source"].encode())
    return go


_I1_BLIND = {"pricing": 'priced after this layer; not evaluated here',
             "site": 'decided by the site after this layer; not evaluated here'}
_NEGATION_MSG = r"boards price oneQubit only"
CALL_SHAPES += [
    CallShape(id="I1/intake-pp-printed-scratch-negation", row="I1", role="free", subject="intake_v2.policy_from_lean", layer="intake",
              run=_build_stub(_with(_dropin(), negation="scratch"), "PolicySubmission"), freed=_NEGATION_MSG, blind_layers=_I1_BLIND,
              note="intake_v2.py:1718; the printed document is the shipped drop-in with `negation` edited, ForShor's build stubbed",
              after="the band route prices a scratch-negation PhaseProduct policy (Q and T from the negation overlay)"),
    CallShape(id="I1/intake-ptp-printed-scratch-negation", row="I1", role="free", subject="intake_v2.policy_from_lean", layer="intake",
              run=_build_stub(_with(_ptp_doc(), negation="scratch"), "PTPPolicySubmission"), freed=_NEGATION_MSG, blind_layers=_I1_BLIND,
              after="the band route prices a scratch-negation PhaseTripleProduct policy (node clean ancilla c+1 instead of 1)"),
    CallShape(id="I1/policy-json-scratch-negation", row="I1", role="free", subject="policy_options.check_table_options", layer="request",
              run=_json_options(negation="scratch"), freed=_NEGATION_MSG, needs_engine=False,
              blind_layers={**_I1_BLIND, "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'},
              note="pack harness/policy_options.py:149 and intake_v2.normalise (the same text)",
              after="the table JSON may carry negation scratch on the plain boards"),
    CallShape(id="I1/tree-board-pp-scratch-negation", row="I1", role="free", subject="tree_route.board.check", layer="request",
              run=_tree_check("pp", scratch_negation=True), freed=r"require the one-qubit negation", needs_engine=False,
              blind_layers=_I1_BLIND, note="tree_route/board.py:51: the tree route's PhaseProduct board",
              after="a tree with `negation := .scratch` is ranked on the PhaseProduct board"),
    CallShape(id="I1/tree-overlay-scratch-negation", row="I1", role="free", subject="tree_overlay._require_board_options", layer="overlay",
              run=_tree_options(scratch_negation=True), freed=r"one-qubit negation only", blind_layers=_I1_BLIND,
              note="export_v2/tree_overlay.py:123", after="the tree overlay prices a scratch-negation tree on the plain boards"),
    CallShape(id="I1/tree-board-full-scratch-negation", row="I1", role="keep", subject="tree_route.board.check", layer="request",
              run=_tree_check("full", scratch_negation=True), freed=r"require the one-qubit negation", needs_engine=False,
              note="the tree route's `full` board prices the order-finding run: scope says the full board stays refused (the same line refuses both boards today; an edit must split them)"),
    CallShape(id="I1/readout-bind-scratch-negation", row="I1", role="keep", subject="readout_overlay.bind_compiled_readout", layer="overlay",
              run=_readout_bind(negation="scratch"), freed=r"unsupported measured benchmark",
              note="readout_overlay.py:110 [F]: the full board stays refused (the refusal also covers benchmark and trial-count; the oneQubit document passes the same clause)"),
    CallShape(id="I1/tree-board-widths-scan", row="I1", role="keep", subject="tree_route.board.check", layer="request",
              run=_tree_check("pp", exact_widths=False), freed=r"exact width rule", needs_engine=False,
              note="RULE-031 (a CHOICE row kept refused): the neighbouring option on the same board"),
    CallShape(id="I1/intake-pp-printed-one-qubit-negation", row="I1", role="neighbour", subject="intake_v2.policy_from_lean", layer="intake",
              run=_build_stub(_dropin(), "PolicySubmission"), note="the same print with the default negation (admitted today)"),
    CallShape(id="I1/intake-ptp-printed-one-qubit-negation", row="I1", role="neighbour", subject="intake_v2.policy_from_lean", layer="intake",
              run=_build_stub(_ptp_doc(), "PTPPolicySubmission"), note="the PhaseTripleProduct print with the default negation (admitted today)"),
    CallShape(id="I1/tree-board-pp-one-qubit-negation", row="I1", role="neighbour", subject="tree_route.board.check", layer="request",
              run=_tree_check("pp"), note="the default negation on the tree route's PhaseProduct board (admitted today)"),
    CallShape(id="I1/policy-json-one-qubit-negation", row="I1", role="neighbour", subject="policy_options.check_table_options", layer="request",
              run=_json_options(negation="oneQubit"), needs_engine=False, note="the explicit default negation in the table JSON (admitted today)"),
]


# ============================================================================================================== I3 (no gate refusal)
def _banded(doc, count=None, k=None):
    out = copy.deepcopy(doc)
    if count is not None:
        out["bands"] = [copy.deepcopy(doc["bands"][0]) for _ in range(count)]
        for index, band in enumerate(out["bands"]):
            band["threshold"] = 1000 - index
    if k is not None:
        out["bands"][0]["k"] = k
    return out


def _tree_bands(count):
    def go():
        from tree_route import board
        from tree_route import starter as tree_starter
        raw = tree_starter.submission([(1000 - i, tree_starter.KARATSUBA) for i in range(count)], "bands")
        return board.check(raw, "pp")
    return go


_I3_BLIND = {"pricing": 'priced after this layer; not evaluated here',
             "site": 'decided by the site after this layer; not evaluated here'}
CALL_SHAPES += [
    CallShape(id="I3/intake-pp-band-k9", row="I3", role="free", subject="intake_v2.policy_from_lean", layer="constants",
              run=_build_stub(_banded(_dropin(), k=9), "PolicySubmission"), freed=r"has k = 9; submissions take 2 <= k <= 8", blind_layers=_I3_BLIND,
              note="MAX_FORSHOR_K at intake_v2.py:60/1714; the printed document is the drop-in with one band's k edited (the refusal precedes the table check)",
              after="a band with k = 9 is built, checked and priced when the constant is raised"),
    CallShape(id="I3/intake-ptp-band-k9", row="I3", role="free", subject="intake_v2.policy_from_lean", layer="constants",
              run=_build_stub(_banded(_ptp_doc(), k=9), "PTPPolicySubmission"), freed=r"has k = 9; submissions take 2 <= k <= 8", blind_layers=_I3_BLIND,
              after="the same on the PhaseTripleProduct band route"),
    CallShape(id="I3/intake-pp-257-bands", row="I3", role="free", subject="intake_v2.policy_from_lean", layer="constants",
              run=_build_stub(_banded(_dropin(), count=257), "PolicySubmission"), freed=r"at most 256 bands; found 257", blind_layers=_I3_BLIND,
              note="MAX_POLICY_BANDS at intake_v2.py:62/94", after="257 bands are admitted when the constant is raised"),
    CallShape(id="I3/intake-ptp-257-bands", row="I3", role="free", subject="intake_v2.policy_from_lean", layer="constants",
              run=_build_stub(_banded(_ptp_doc(), count=257), "PTPPolicySubmission"), freed=r"at most 256 bands; found 257", blind_layers=_I3_BLIND,
              after="the same on the PhaseTripleProduct band route"),
    CallShape(id="I3/tree-board-257-bands", row="I3", role="free", subject="tree_route.board.check", layer="constants",
              run=_tree_bands(257), freed=r"at most 256 bands; found 257", needs_engine=False, blind_layers=_I3_BLIND,
              note="the tree route's own copy of the constant (tree_route/board.py:23); no k limit was found in the tree route's Python (a valid k = 9 table is needed to test it)",
              after="257 bands are admitted on the tree route when the constant is raised"),
    CallShape(id="I3/readout-bind-band-k9", row="I3", role="free", subject="readout_overlay.bind_compiled_readout", layer="constants",
              run=_readout_bind(bands=_banded(json.loads(__import__('gzip').decompress((DATA / 'readout_submitted_931bbf1.json.gz').read_bytes()))['document'], k=9)['bands']),
              freed=r"invalid measured policy bands", blind_layers=_I3_BLIND,
              note="readout_overlay.py:101/115 imports the constant from intake_v2: no frozen byte moves; the full board's bind follows the intake constant",
              after="the full board's bind admits a k = 9 band"),
    CallShape(id="I3/readout-bind-257-bands", row="I3", role="free", subject="readout_overlay.bind_compiled_readout", layer="constants",
              run=_readout_bind(bands=_banded(json.loads(__import__('gzip').decompress((DATA / 'readout_submitted_931bbf1.json.gz').read_bytes()))['document'], count=257)['bands']),
              freed=r"invalid measured policy bands", blind_layers=_I3_BLIND, after="the full board's bind admits 257 bands"),
    CallShape(id="I3/intake-pp-band-k1", row="I3", role="keep", subject="intake_v2.policy_from_lean", layer="constants",
              run=_build_stub(_banded(_dropin(), k=1), "PolicySubmission"), freed=r"has k = 1; submissions take 2 <= k <= 8",
              note="the lower bound k >= 2 is a mathematical floor (RULE-034 names 2..8): it stays refused"),
    CallShape(id="I3/intake-pp-no-bands", row="I3", role="keep", subject="intake_v2.policy_from_lean", layer="constants",
              run=_build_stub(_banded(_dropin(), count=0), "PolicySubmission"), freed=r"needs at least one band",
              note="the lower bound of RULE-033 (1 band) stays refused"),
    CallShape(id="I3/intake-pp-256-bands", row="I3", role="neighbour", subject="intake_v2.policy_from_lean", layer="constants",
              run=_build_stub(_banded(_dropin(), count=256), "PolicySubmission"), note="exactly 256 bands are priced today (the boundary)"),
    CallShape(id="I3/intake-pp-k3-k2", row="I3", role="neighbour", subject="intake_v2.policy_from_lean", layer="constants",
              run=_build_stub(_dropin(), "PolicySubmission"), note="the shipped drop-in (k = 3 and 2) is inside the limits"),
    CallShape(id="I3/tree-board-256-bands", row="I3", role="neighbour", subject="tree_route.board.check", layer="constants",
              run=_tree_bands(256), note="exactly 256 bands pass the tree board today (the boundary)"),
]
