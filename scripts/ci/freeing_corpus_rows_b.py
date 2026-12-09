"""Freed-shape corpus, row group B: C1 C2 C3 C4 C5 H4 H6 H7 and the keep controls K-129 K-133 K-134 K-135 K-142 (WS-V S2a).

`TEXT_SHAPES` are Lean bodies crossed with boards x headers; `CALL_SHAPES` are calls into pure-Python layers below the gate. See
`freeing_corpus.py` for the contract. Every shape was run at the base commit 3fb02c0 (`freeing_corpus.py show <id>`).

Rows C1-C5 are the approximate-QFT driver (`submittedAqftDriver`) beside a catalytic step, `.catalyticB2`, a synthesis method
or a PhaseProduct leaf, on the HRS-PP-hybrid (C1) and on the reference multiplication (C2-C5). The driver is a PhaseProduct-board
option, so those bodies use the `PolicySubmission` board only. Rows with no gate refusal (C3, H7) are CallShapes against the
intake binders and the overlay refusal functions; C5's price-time half is CallShapes at mapping / pricing / request.
"""
from __future__ import annotations

import copy
import gzip
import json
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

from freeing_corpus import CallShape, TextShape                      # noqa: F401
from source_gate_surface import _DESIGN, _MEASURED                    # the main corpus' own templates

PP = ("PolicySubmission",)
PRIMARY_POLICY = ("PolicySubmission", "policy")        # headers that import no design framework: for bodies with no full-run design

HYBRID = 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
CUTS = 'def submittedHybridApproxCT : Shor.HybridApproxCT := { wide := some 85 }\n'
CAT = '(.catalytic ⟨1, 3, by decide, by decide, by decide⟩)'
DRV = 'def submittedAqftDriver : Shor.AqftDriver := { work := .directCT 85, dataCarry := .classic 60 }\n'
DRV_ARITH = 'def submittedAqftDriver : Shor.AqftDriver := { scratch := .arithmeticCT 85 }\n'
DRV_ALL = 'def submittedAqftDriver : Shor.AqftDriver := { work := .directCT 85, dataCarry := .directCT 85, scratch := .directCT 85 }\n'
DRV_EXACT = 'def submittedAqftDriver : Shor.AqftDriver := { }\n'
B2 = 'def submittedPrimitive : Shor.PrimitiveSynthesis := .catalyticB2\n'
B2_DEFAULT = 'def submittedPrimitive : Shor.PrimitiveSynthesis := .rossSelinger\n'      # the explicit default: accepted
CE = '⟨1, 3, by decide, by decide, by decide⟩'
RS = '.rossSelinger'


def leaf(value):
    return f'def submittedPhaseLeaf : Shor.PhaseLeaf := {value}\n'


UNIFORM = leaf('.uniform')
CMA = leaf(f'.cma {CE}')
CMA_BITS_REST = leaf(f'.cma {CE} (some 24) .fallback')
FALLBACK_LEAF = leaf('.rotations .fallback')
DIRECT_LEAF = leaf('.rotations .direct')
DEFAULT_LEAF = leaf('.rotations .rossSelinger')       # the explicit default leaf: omission


def design(fields, *pre):
    """measured readout + the given declarations + a full-run design: every design shape shares this layout (twins are line-aligned)."""
    return _MEASURED + ''.join(pre) + _DESIGN.format(fields)


def plain(*decls):
    """measured readout + the given declarations, no full-run design."""
    return _MEASURED + ''.join(decls)


# ----------------------------------------------------------------------------------------------------- fixtures for call shapes
_PYTESTS = Path(__file__).resolve().parents[2] / "evaluation" / "export_v2" / "pytests"
DATA = _PYTESTS / "data"
B2_SEL = {"schema": "forshor.primitive-selection/v1", "scope": "pp", "backend": "catalytic-b2"}
B3_SEL = dict(B2_SEL, backend="adaptive-b3")
DRIVER = {"schema": "forshor.aqft-driver/v1", "work": {"choice": "directCT", "t": 85}}
CAT_STEP = {"backend": "catalytic", "max_error": "1e-3"}


def _gz(name):
    return json.loads(gzip.decompress((DATA / f"{name}.json.gz").read_bytes()))


@lru_cache(maxsize=None)
def _measured_doc():
    return _gz("readout_submitted_931bbf1")["document"]            # the real measured reference export (ForShor print)


@lru_cache(maxsize=None)
def _ref_driver_doc():
    return _gz("aqft_reference_driver_A")                           # real print: measured reference + submitted_aqft_driver


@lru_cache(maxsize=None)
def _hyb_driver_doc():
    return _gz("aqft_hybrid_driver_B")                              # real print: measured hybrid + submitted_aqft_driver


@lru_cache(maxsize=None)
def _hyb_doc():
    import _hybrid_support as S
    return S.raw("B")                                               # real print: measured HRS-PP-hybrid, no driver


def _full_run(**body):
    return {"schema": "forshor.full-run-selection/v1", "design": {"schema": "forshor.design-local/v1", **body}}


def _leaf_doc(**keys):
    return {"schema": "forshor.policy-submission/v1", "submitted_readout": "coherent", "bands": [], **keys}


def _leaf_sel(**k):
    from export_v2 import phase_leaf as L
    return {"schema": L.SCHEMA, **k}


@lru_cache(maxsize=None)
def _ctx():
    """(engine, reference policy at exact widths, its coherent full price with the census): the cheap pieces the overlay seams need."""
    from export_v2 import engine
    eng = engine.load()
    P = eng.library.sto_reference_policies()[eng.tables.PAIR].with_widths("exact")
    return eng, P, eng.fullalg.price_full(P, 2048, 1e-2, detail=True)


@lru_cache(maxsize=None)
def _template():
    import _hybrid_support as S
    return S.template_policy(), S.coherent_of("template")


def _view_measured():
    from export_v2 import pricing
    P, full = _template()
    v = {k: full.get(k) for k in pricing.FULL_KEYS}
    pricing.full_hooks(P, full, v, "1e-2", measured=True)
    return P, full, v


def _request(**kw):
    """`request._build_request` with placeholder submission metadata: the refusals under test precede every lookup and every price."""
    from export_v2 import mapping, request
    eng, P, _full = _ctx()
    common = dict(model=None, store=None, head_sha="0" * 40, pull_number=1, github_login="x", run_id="1", submitted_at="t",
                  evaluated_at="t", archive_commit="0" * 40, accepted_ids=[], evaluation_key="k", base_generation=0, number=1)
    return request._build_request(eng.library.sto_reference_policies()[eng.tables.PAIR].to_json(), **common, **kw)


def _prep_words():
    from export_v2 import mapping
    return {k: {} for k in mapping.DELTA_KEYS}


def _lean_source(*body):
    """A Policy.lean as the intake tests write it: the primitive framework imported, the given declarations, then data."""
    return ("import ForShor.ShorVerification.Framework.Policy\nimport ForShor.ShorVerification.Framework.PrimitiveSynthesis\n"
            "namespace PolicySubmission\n" + "".join(b + "\n" for b in body) + "def points := #[1, 2, 3]\nend PolicySubmission\n")


_MEASURED_LINE = "def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }"
_B2_LINE = "def submittedPrimitive : Shor.PrimitiveSynthesis := .catalyticB2"
_B3_LINE = "def submittedPrimitive : Shor.PrimitiveSynthesis := .adaptiveB3"


# ============================================================================================================== C1 RULE-130/138, hybrid halves
_C1_EXCL = r"declared beside an approximate-QFT driver \(`submittedAqftDriver`\).*aqftExclusive"
_C1_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": 'priced after this layer; not evaluated here',
             "site": 'decided by the site after this layer; not evaluated here'}
_C1_LEAF_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                  "pricing": 'priced after this layer; not evaluated here',
                  "site": 'decided by the site after this layer; not evaluated here'}

TEXT_SHAPES = [
    TextShape(id="C1/b2-driver-hybrid", row="C1", role="free", body=plain(HYBRID, DRV, B2), twin=plain(HYBRID, DRV, B2_DEFAULT),
              boards=PP, primary=PRIMARY_POLICY, freed=_C1_EXCL, blind_layers=_C1_BLIND,
              after="gate accepts: the driver (folded into the hybrid's cuts) beside submittedPrimitive := .catalyticB2; priced, not proved"),
    TextShape(id="C1/b2-driver-hybrid-cuts", row="C1", role="free", body=plain(HYBRID, CUTS, DRV, B2),
              twin=plain(HYBRID, CUTS, DRV, B2_DEFAULT), boards=PP, primary=PRIMARY_POLICY, freed=_C1_EXCL, blind_layers=_C1_BLIND,
              after="gate accepts: the driver beside explicit approximate-CT cuts and catalyticB2 on the hybrid"),
    TextShape(id="C1/uniform-leaf-driver-hybrid", row="C1", role="free", body=plain(HYBRID, DRV, UNIFORM),
              twin=plain(HYBRID, DRV, FALLBACK_LEAF), boards=PP, freed=r"R:leaf-aqft: a uniform leaf", blind_layers=_C1_LEAF_BLIND,
              after="gate accepts: a uniform leaf (the catalyticB2 leaf) beside the driver on the hybrid (leaf-aqft hybrid exemption widened to uniform)"),
    TextShape(id="C1/cma-leaf-driver-hybrid", row="C1", role="free", body=plain(HYBRID, DRV, CMA),
              twin=plain(HYBRID, DRV, FALLBACK_LEAF), boards=PP, freed=r"R:leaf-aqft: a cma leaf", blind_layers=_C1_LEAF_BLIND,
              after="gate accepts: a cma leaf beside the driver on the hybrid (the driver is the hybrid's cuts, pp_cma prices the approx_qft rows)"),
    TextShape(id="C1/cma-bits-rest-leaf-driver-hybrid-cuts", row="C1", role="free", body=plain(HYBRID, CUTS, DRV, CMA_BITS_REST),
              twin=plain(HYBRID, CUTS, DRV, FALLBACK_LEAF), boards=PP, freed=r"R:leaf-aqft: a cma leaf", blind_layers=_C1_LEAF_BLIND,
              after="gate accepts: a cma leaf with a cutoff and a rest method beside the driver and explicit cuts on the hybrid"),
    # controls
    TextShape(id="C1/b2-driver-hybrid-step4-catalytic", row="C1", role="keep", body=design(f'step4 := some {CAT}', HYBRID, DRV, B2),
              freed=r"catalytic phase-product step \(`step4`\) beside `def submittedComparator", boards=PP, primary=PRIMARY_POLICY,
              note="step 4 catalytic stays refused beside the hybrid (A1 narrows RULE-110 to steps 1/2/5), with or without the driver and B2"),
    # neighbours (accepted today)
    TextShape(id="C1/driver-hybrid-fallback-leaf", row="C1", role="neighbour", body=plain(HYBRID, DRV, FALLBACK_LEAF), boards=PP,
              note="the leaf-aqft hybrid exemption: a rotations leaf beside the driver on the hybrid is admitted today (twin of the free leaf shapes)"),
    TextShape(id="C1/driver-hybrid-cuts", row="C1", role="neighbour", body=plain(HYBRID, CUTS, DRV), boards=PP, primary=PRIMARY_POLICY,
              note="driver beside the hybrid's cuts, no primitive or leaf: admitted today"),
    TextShape(id="C1/b2-hybrid", row="C1", role="neighbour", body=plain(HYBRID, B2), boards=PP, primary=PRIMARY_POLICY,
              note="catalyticB2 beside the hybrid without a driver: admitted today"),
]

# ============================================================================================================== C2 RULE-112 driver + catalytic step
_C2_FREED = r"catalytic phase-product step \(`step[1245]`\) beside an approximate-QFT driver"
_C2_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": 'priced after this layer; not evaluated here',
             "site": 'decided by the site after this layer; not evaluated here'}

TEXT_SHAPES += [
    TextShape(id="C2/step2-catalytic-driver", row="C2", role="free", body=design(f'step2 := some {CAT}', DRV),
              twin=design(f'step2 := some {RS}', DRV), freed=_C2_FREED, boards=PP, blind_layers=_C2_BLIND,
              after="gate accepts: catalytic step 2 beside the approximate-QFT driver on the reference multiplication; one division of the pool, priced"),
    TextShape(id="C2/step1-catalytic-driver", row="C2", role="free", body=design(f'step1 := some {CAT}', DRV),
              twin=design(f'step1 := some {RS}', DRV), freed=_C2_FREED, boards=PP, blind_layers=_C2_BLIND,
              after="gate accepts: catalytic step 1 beside the driver"),
    TextShape(id="C2/step4-catalytic-driver-all-roles", row="C2", role="free", body=design(f'step4 := some {CAT}', DRV_ALL),
              twin=design(f'step4 := some {RS}', DRV_ALL), freed=_C2_FREED, boards=PP, blind_layers=_C2_BLIND,
              after="gate accepts: catalytic step 4 beside a driver that approximates all three roles"),
    TextShape(id="C2/step5-catalytic-driver-arith", row="C2", role="free", body=design(f'step5 := some {CAT}', DRV_ARITH),
              twin=design(f'step5 := some {RS}', DRV_ARITH), freed=_C2_FREED, boards=PP, blind_layers=_C2_BLIND,
              after="gate accepts: catalytic step 5 beside an arithmeticCT scratch driver"),
    TextShape(id="C2/step2-step5-catalytic-driver", row="C2", role="free", body=design(f'step2 := some {CAT}, step5 := some {CAT}', DRV),
              twin=design(f'step2 := some {RS}, step5 := some {RS}', DRV), freed=_C2_FREED, boards=PP, blind_layers=_C2_BLIND,
              after="gate accepts: two catalytic steps beside the driver (one ledger holds driver + steps + prep)"),
    TextShape(id="C2/step4-catalytic-driver-hybrid", row="C2", role="keep", body=design(f'step4 := some {CAT}', HYBRID, DRV),
              freed=r"catalytic phase-product step \(`step4`\) beside `def submittedComparator", boards=PP,
              note="on the hybrid a catalytic step 4 stays refused (RULE-110 narrowed to steps 1/2/5 by A1); the driver there is the hybrid's cuts"),
    TextShape(id="C2/step2-rs-driver", row="C2", role="neighbour", body=design(f'step2 := some {RS}', DRV), boards=PP,
              note="the explicit Ross-Selinger step beside the driver is admitted today: the twin of the free C2 shapes"),
    TextShape(id="C2/step2-catalytic-exact-driver", row="C2", role="neighbour", body=design(f'step2 := some {CAT}', DRV_EXACT), boards=PP,
              note="`{ }` is the all-exact driver, i.e. omission: a catalytic step beside it is admitted today"),
    TextShape(id="C2/step2-catalytic", row="C2", role="neighbour", body=design(f'step2 := some {CAT}'), boards=PP,
              note="a catalytic step with no driver is admitted today"),
]

# ============================================================================================================== C4 RULE-115/139 driver + method / rotations leaf
_C4_METHOD = r"sets a synthesis method \(`[^`]+`\) beside an approximate-QFT driver"
_C4_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": 'priced after this layer; not evaluated here'}
_C4_LEAF_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                  "pricing": 'priced after this layer; not evaluated here'}

TEXT_SHAPES += [
    TextShape(id="C4/step2-fallback-driver", row="C4", role="free", body=design('step2 := some .fallback', DRV),
              twin=design(f'step2 := some {RS}', DRV), freed=_C4_METHOD, boards=PP, blind_layers=_C4_BLIND,
              after="gate accepts: a Step 2 synthesis method beside the driver on the reference multiplication; expected T, priced"),
    TextShape(id="C4/synthesis-global-driver", row="C4", role="free", body=design('synthesis := some .mixedFallback', DRV),
              twin=design(f'synthesis := some {RS}', DRV), freed=_C4_METHOD, boards=PP, blind_layers=_C4_BLIND,
              after="gate accepts: the global synthesis method beside the driver (the rest includes the driver's direct CPhase rotations)"),
    TextShape(id="C4/data-rotations-direct-driver", row="C4", role="free", body=design('dataRotations := some .direct', DRV_ARITH),
              twin=design(f'dataRotations := some {RS}', DRV_ARITH), freed=_C4_METHOD, boards=PP, blind_layers=_C4_BLIND,
              after="gate accepts: a family rotation method on a role the driver does not build"),
    TextShape(id="C4/step5-direct-driver", row="C4", role="free", body=design('step5 := some .direct', DRV),
              twin=design(f'step5 := some {RS}', DRV), freed=_C4_METHOD, boards=PP, blind_layers=_C4_BLIND,
              after="gate accepts: Step 5 method beside the driver"),
    TextShape(id="C4/rotations-fallback-leaf-driver", row="C4", role="free", body=plain(DRV, FALLBACK_LEAF),
              twin=plain(DRV, DEFAULT_LEAF), freed=r"R:leaf-aqft: a rotations leaf", boards=PP, blind_layers=_C4_LEAF_BLIND,
              after="gate accepts: a rotations (non-default) leaf beside the driver on the reference multiplication (RULE-139)"),
    TextShape(id="C4/rotations-direct-leaf-driver", row="C4", role="free", body=plain(DRV_ARITH, DIRECT_LEAF),
              twin=plain(DRV_ARITH, DEFAULT_LEAF), freed=r"R:leaf-aqft: a rotations leaf", boards=PP, blind_layers=_C4_LEAF_BLIND,
              after="gate accepts: a direct rotations leaf beside an arithmeticCT driver"),
    TextShape(id="C4/exponent-rotations-driver", row="C4", role="keep", body=design('exponentRotations := some .direct', DRV),
              freed=r"names a per-family rotation backend \(`exponentRotations`\)", boards=PP,
              note="exponentRotations names a family the semiclassical readout removes; it stays refused by name (not a driver-role method)"),
    TextShape(id="C4/step2-rs-driver", row="C4", role="neighbour", body=design(f'step2 := some {RS}, synthesis := some {RS}', DRV), boards=PP,
              note="explicit Ross-Selinger step and global beside the driver: admitted today"),
    TextShape(id="C4/synthesis-global-driver-hybrid", row="C4", role="neighbour", body=design('synthesis := some .fallback', HYBRID, DRV), boards=PP,
              note="on the hybrid the driver is the cuts and a method beside it is admitted today (L:401 `c == .hrsPPHybrid`)"),
]

# ============================================================================================================== C5 RULE-130/138, reference halves (gate text)
_C5_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": 'priced after this layer; not evaluated here',
             "site": 'decided by the site after this layer; not evaluated here'}

TEXT_SHAPES += [
    TextShape(id="C5/b2-driver-reference", row="C5", role="free", body=plain(DRV, B2), twin=plain(DRV, B2_DEFAULT), boards=PP,
              primary=PRIMARY_POLICY, freed=_C1_EXCL, blind_layers=_C5_BLIND,
              after="gate accepts: the driver beside submittedPrimitive := .catalyticB2 on the reference multiplication; priced, not proved"),
    TextShape(id="C5/b2-driver-arith-reference", row="C5", role="free", body=plain(DRV_ARITH, B2), twin=plain(DRV_ARITH, B2_DEFAULT),
              boards=PP, primary=PRIMARY_POLICY, freed=_C1_EXCL, blind_layers=_C5_BLIND,
              after="gate accepts: an arithmeticCT scratch driver beside catalyticB2 (the middle products become B2 sites)"),
    TextShape(id="C5/uniform-leaf-driver-reference", row="C5", role="free", body=plain(DRV, UNIFORM), twin=plain(DRV, DEFAULT_LEAF),
              boards=PP, freed=r"R:leaf-aqft: a uniform leaf", blind_layers=_C5_BLIND,
              after="gate accepts: the uniform leaf beside the driver on the reference multiplication"),
    TextShape(id="C5/cma-leaf-driver-reference", row="C5", role="free", body=plain(DRV, CMA), twin=plain(DRV, DEFAULT_LEAF), boards=PP,
              freed=r"R:leaf-aqft: a cma leaf", blind_layers=_C5_BLIND,
              after="gate accepts: a cma leaf beside the driver on the reference multiplication"),
    TextShape(id="C5/cma-bits-rest-leaf-driver-reference", row="C5", role="free", body=plain(DRV_ALL, CMA_BITS_REST),
              twin=plain(DRV_ALL, DEFAULT_LEAF), boards=PP, freed=r"R:leaf-aqft: a cma leaf", blind_layers=_C5_BLIND,
              after="gate accepts: a cma leaf with cutoff and rest beside an all-roles driver"),
    TextShape(id="C5/b2-driver-reference-twice-leaf", row="C5", role="neighbour", body=plain(DRV, DEFAULT_LEAF, B2_DEFAULT), boards=PP,
              primary=PRIMARY_POLICY, note="explicit default leaf and primitive beside the driver: admitted today"),
]

# ============================================================================================================== H4 RULE-136 leaf beside a multiplier topology
_H4_FREED = r"R:leaf-design: the full-run design names `(?:multiplier|quotientStream|splitCompare)`"
_H4_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "gate": 'decided by the gate after this layer; not evaluated here',
             "pricing": 'priced after this layer; not evaluated here'}

TEXT_SHAPES += [
    TextShape(id="H4/cma-leaf-quotient-stream", row="H4", role="free", body=design('multiplier := .quotientStream', CMA),
              twin=design('data := some ⟨.rossSelinger, .exact⟩', CMA), freed=_H4_FREED, boards=PP, blind_layers=_H4_BLIND,
              after="gate accepts: a cma leaf beside multiplier := .quotientStream, priced on the quotient-stream census"),
    TextShape(id="H4/cma-leaf-split-compare", row="H4", role="free", body=design('multiplier := .splitCompare', CMA),
              twin=design('data := some ⟨.rossSelinger, .exact⟩', CMA), freed=_H4_FREED, boards=PP, blind_layers=_H4_BLIND,
              after="gate accepts: a cma leaf beside multiplier := .splitCompare"),
    TextShape(id="H4/rotations-leaf-quotient-stream", row="H4", role="free", body=design('multiplier := .quotientStream', FALLBACK_LEAF),
              twin=design('data := some ⟨.rossSelinger, .exact⟩', FALLBACK_LEAF), freed=_H4_FREED, boards=PP, blind_layers=_H4_BLIND,
              after="gate accepts: a rotations (non-default) leaf beside multiplier := .quotientStream"),
    TextShape(id="H4/rotations-leaf-split-compare-step", row="H4", role="free",
              body=design(f'multiplier := .splitCompare, step2 := some {RS}', DIRECT_LEAF),
              twin=design(f'data := some ⟨.rossSelinger, .exact⟩, step2 := some {RS}', DIRECT_LEAF), freed=_H4_FREED, boards=PP,
              blind_layers=_H4_BLIND, after="gate accepts: a direct rotations leaf beside splitCompare with an explicit Step 2 override"),
    # H3 (selectiveKick) is deferred: the kick stays refused by name next to a leaf
    TextShape(id="H4/cma-leaf-selective-kick", row="H4", role="keep", body=design('step4 := some (.selectiveKick { maxGradientBits := 8 })', CMA),
              freed=r"R:leaf-design: the full-run design names `selectiveKick`", boards=PP,
              note="H3 (selectiveKick) is deferred: the kick stays refused beside a leaf"),
    TextShape(id="H4/rotations-leaf-selective-kick", row="H4", role="keep",
              body=design('step4 := some (.selectiveKick { maxGradientBits := 8 })', FALLBACK_LEAF),
              freed=r"R:leaf-design: the full-run design names `selectiveKick`", boards=PP,
              note="same, rotations leaf"),
    TextShape(id="H4/cma-leaf-design", row="H4", role="neighbour", body=design('data := some ⟨.rossSelinger, .exact⟩', CMA), boards=PP,
              note="a cma leaf beside a reference-topology design is admitted today"),
]

# ============================================================================================================== H6 RULE-140 explicit RS step beside B2 / uniform leaf
_H6_FREED = r"R:primitive-default-step"
_H6_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here',
             "pricing": 'priced after this layer; not evaluated here'}

TEXT_SHAPES += [
    TextShape(id="H6/b2-step2-rs", row="H6", role="free", body=design(f'step2 := some {RS}', B2), twin=design('step2 := some .fallback', B2),
              freed=_H6_FREED, boards=PP, blind_layers=_H6_BLIND,
              after="gate accepts: an explicit Ross-Selinger Step 2 beside catalyticB2 (B2 does not kick that step); priced"),
    TextShape(id="H6/b2-step1-rs", row="H6", role="free", body=design(f'step1 := some {RS}', B2), twin=design('step1 := some .fallback', B2),
              freed=_H6_FREED, boards=PP, blind_layers=_H6_BLIND, after="gate accepts: an explicit Ross-Selinger Step 1 beside catalyticB2"),
    TextShape(id="H6/b2-step4-rs", row="H6", role="free", body=design(f'step4 := some {RS}', B2), twin=design('step4 := some .fallback', B2),
              freed=_H6_FREED, boards=PP, blind_layers=_H6_BLIND, after="gate accepts: an explicit Ross-Selinger Step 4 beside catalyticB2"),
    TextShape(id="H6/b2-step2-step5-rs", row="H6", role="free", body=design(f'step2 := some {RS}, step5 := some {RS}', B2),
              twin=design('step2 := some .fallback, step5 := some .fallback', B2), freed=_H6_FREED, boards=PP, blind_layers=_H6_BLIND,
              after="gate accepts: two explicit Ross-Selinger steps beside catalyticB2"),
    TextShape(id="H6/uniform-leaf-step2-rs", row="H6", role="free", body=design(f'step2 := some {RS}', UNIFORM),
              twin=design('step2 := some .fallback', UNIFORM), freed=_H6_FREED, boards=PP, blind_layers=_H6_BLIND,
              after="gate accepts: an explicit Ross-Selinger Step 2 beside the uniform leaf (the same legacy document)"),
    TextShape(id="H6/b2-hybrid-step2-rs", row="H6", role="free", body=design(f'step2 := some {RS}', HYBRID, B2),
              twin=design('step2 := some .fallback', HYBRID, B2), freed=_H6_FREED, boards=PP, blind_layers=_H6_BLIND,
              after="gate accepts: an explicit Ross-Selinger Step 2 beside catalyticB2 on the hybrid"),
    TextShape(id="H6/b2-step2-fallback", row="H6", role="neighbour", body=design('step2 := some .fallback', B2), boards=PP,
              note="a synthesis-method step override beside B2 is admitted today: the twin of the free H6 shapes"),
    TextShape(id="H6/b2-step2-catalytic", row="H6", role="neighbour", body=design(f'step2 := some {CAT}', B2), boards=PP,
              note="a catalytic step beside B2 passes the gate today (refused at the intake: row C3)"),
]

# ============================================================================================================== K-135 / K-133 / K-134 text controls
_K135 = r"R:leaf-twice: `submittedPrimitive := \.catalyticB2` is the uniform leaf"
TEXT_SHAPES += [
    TextShape(id="K-135/b2-fallback-leaf", row="K-135", role="keep", body=plain(B2, FALLBACK_LEAF), freed=_K135, boards=PP,
              note="RULE-135: a non-default leaf and .catalyticB2 are two global assignments of every leaf site (semantic, kept)"),
    TextShape(id="K-135/b2-cma-leaf", row="K-135", role="keep", body=plain(B2, CMA), freed=_K135, boards=PP, note="RULE-135, cma leaf"),
    TextShape(id="K-135/b2-direct-leaf", row="K-135", role="keep", body=plain(B2, DIRECT_LEAF), freed=_K135, boards=PP, note="RULE-135, direct leaf"),
    TextShape(id="K-135/b2-uniform-leaf", row="K-135", role="keep", body=plain(B2, UNIFORM), freed=_K135, boards=PP,
              note="RULE-135: .uniform IS the B2 leaf, declared twice"),
    TextShape(id="K-135/b2-default-leaf", row="K-135", role="neighbour", body=plain(B2, DEFAULT_LEAF), boards=PP,
              note="the explicit default leaf is omission, so it passes beside B2"),
    TextShape(id="K-133/cma-rest-without-bits", row="K-133", role="keep", body=plain(leaf(f'.cma {CE} .direct')),
              freed=r"R:leaf-rest: `rest` is the method of the leaves wider than `maxLeafBits`", boards=PP,
              note="RULE-133: rest names nothing without a cutoff (semantic, kept)"),
    TextShape(id="K-133/cma-none-rest", row="K-133", role="keep", body=plain(leaf(f'.cma {CE} none .fallback')),
              freed=r"R:leaf-rest: `rest` is the method of the leaves wider than `maxLeafBits`", boards=PP, note="RULE-133 with `none` spelled"),
    TextShape(id="K-133/cma-bits-rest", row="K-133", role="neighbour", body=plain(leaf(f'.cma {CE} (some 8) .direct')), boards=PP,
              note="rest beside a cutoff is admitted today"),
    TextShape(id="K-134/cma-bits-zero", row="K-134", role="keep", body=plain(leaf(f'.cma {CE} (some 0)')),
              freed=r"R:leaf-max-leaf-bits: a cma leaf's `maxLeafBits` must be at least 1", boards=PP,
              note="RULE-134: (some 0) leaves no catalytic shape; a vacuous claim (semantic, kept)"),
    TextShape(id="K-134/cma-bits-zero-rest", row="K-134", role="keep", body=plain(leaf(f'.cma {CE} (some 0) .fallback')),
              freed=r"R:leaf-max-leaf-bits: a cma leaf's `maxLeafBits` must be at least 1", boards=PP, note="RULE-134 with a rest"),
    TextShape(id="K-134/cma-bits-one", row="K-134", role="neighbour", body=plain(leaf(f'.cma {CE} (some 1)')), boards=PP,
              note="a cutoff of 1 is admitted today"),
]

CALL_SHAPES = []


def _add(*shapes):
    CALL_SHAPES.extend(shapes)


def _refuses(call):
    """`run` helper: execute and return a fixed token; a refusal propagates as the exception the framework records."""
    def run():
        call()
        return "accepted"
    return run


# ============================================================================================================== C1 call shapes (hybrid)
def _beside(doc, **extra):
    from intake_v2 import check_full_board_primitive_beside
    return check_full_board_primitive_beside({**doc, **extra})


def _leaf_beside(**keys):
    import intake_v2
    return intake_v2.check_leaf_beside(_leaf_doc(**keys))


_C1_CALL_BLIND = {"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'}
_add(
    CallShape(id="C1/intake-b2-beside-hybrid-driver", row="C1", role="free", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_hyb_driver_doc(), submitted_primitive=B2_SEL)), freed=r"R:exclusive: submittedAqftDriver and submittedPrimitive",
              blind_layers=_C1_CALL_BLIND, after="intake accepts the hybrid driver beside catalyticB2 (the binder dispatches on the hybrid label); the driver is folded into the cuts first"),
    CallShape(id="C1/request-b2-beside-hybrid-driver", row="C1", role="free", layer="request", subject="export_v2.request._build_request",
              run=_refuses(lambda: _request(hybrid=object(), full_primitive=B2_SEL, pp_preparation=_prep_words(), aqft_hybrid=DRIVER)),
              freed=r"^R:exclusive: an aqft driver on the hybrid is not priced beside a primitive",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="the request builder takes the hybrid's driver key beside a full-board primitive and goes on to price it"),
    CallShape(id="C1/intake-cma-leaf-beside-hybrid-driver", row="C1", role="free", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _leaf_beside(submitted_phase_leaf=_leaf_sel(form="cma", max_error="25e-5"), submitted_aqft_driver=DRIVER,
                                                submitted_comparator=__import__("intake_v2").COMPARATOR_LABEL)),
              freed=r"R:leaf-aqft: a cma PhaseProduct leaf is not priced beside an approximate-QFT driver",
              blind_layers={"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'},
              after="intake accepts a cma leaf beside the driver on the hybrid (the cuts carry the driver)"),
    CallShape(id="C1/intake-cma-bits-leaf-beside-hybrid-driver", row="C1", role="free", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _leaf_beside(submitted_phase_leaf=_leaf_sel(form="cma", max_error="25e-5", max_leaf_bits=24, rest="mixed_fallback"),
                                                submitted_aqft_driver=DRIVER, submitted_comparator=__import__("intake_v2").COMPARATOR_LABEL)),
              freed=r"R:leaf-aqft: a cma PhaseProduct leaf is not priced beside an approximate-QFT driver",
              blind_layers={"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'},
              after="intake accepts a cma leaf with a cutoff and rest beside the hybrid's driver"),
    CallShape(id="C1/overlay-hybrid-scratch-role-driver", row="C1", role="keep", layer="overlay", subject="intake_v2.compiled_aqft",
              run=_refuses(lambda: __import__("intake_v2").compiled_aqft(
                  {**_hyb_driver_doc(), "submitted_aqft_driver": {**_hyb_driver_doc()["submitted_aqft_driver"],
                                                                  "scratch": {"choice": "directCT", "t": 3}}})),
              freed=r"R:aqft-hybrid-scratch", note="the hybrid has no scratch register: a driver naming the scratch role stays refused by name"),
    CallShape(id="C1/intake-rotations-leaf-beside-hybrid-driver", row="C1", role="neighbour", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _leaf_beside(submitted_phase_leaf=_leaf_sel(form="rotations", method="fallback"), submitted_aqft_driver=DRIVER,
                                                submitted_comparator=__import__("intake_v2").COMPARATOR_LABEL)),
              note="the leaf-aqft hybrid exemption: a rotations leaf beside the hybrid's driver is accepted today"),
    CallShape(id="C1/intake-b2-beside-hybrid", row="C1", role="neighbour", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_hyb_doc(), submitted_primitive=B2_SEL)), note="catalyticB2 beside the hybrid without a driver is accepted today"),
)

# ============================================================================================================== C2 call shapes
_C2_CALL_BLIND = {"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'}
_add(
    CallShape(id="C2/intake-catalytic-step2-beside-reference-driver", row="C2", role="free", layer="intake", subject="intake_v2.check_aqft_beside",
              run=_refuses(lambda: __import__("intake_v2").check_aqft_beside({**_ref_driver_doc(), "submitted_full_run": _full_run(phase_product={"step2": CAT_STEP})})),
              freed=r"^R:aqft-catalytic-step: an approximate-QFT driver beside a catalytic phase-product step", blind_layers=_C2_CALL_BLIND,
              after="intake accepts a catalytic Step 2 beside the reference driver; the driver binder hands both to one division of the pool"),
    CallShape(id="C2/intake-catalytic-step4-beside-reference-driver", row="C2", role="free", layer="intake", subject="intake_v2.compiled_aqft",
              run=_refuses(lambda: __import__("intake_v2").compiled_aqft({**_ref_driver_doc(), "submitted_full_run": _full_run(phase_product={"step4": CAT_STEP})})),
              freed=r"R:aqft-catalytic-step", blind_layers=_C2_CALL_BLIND, after="the compiled driver binder accepts a catalytic Step 4"),
    CallShape(id="C2/intake-catalytic-step5-beside-hybrid-driver", row="C2", role="free", layer="intake", subject="intake_v2.check_aqft_beside",
              run=_refuses(lambda: __import__("intake_v2").check_aqft_beside({**_hyb_driver_doc(), "submitted_full_run": _full_run(phase_product={"step5": CAT_STEP})})),
              freed=r"^R:aqft-catalytic-step", blind_layers=_C2_CALL_BLIND,
              note="on the hybrid a catalytic step is ALSO refused by RULE-110 (A1 frees steps 1/2/5 only): this shape needs C2 and A1 together",
              after="intake accepts a catalytic Step 5 beside the hybrid's driver once A1 lands"),
    CallShape(id="C2/overlay-design-plan-catalytic-step", row="C2", role="free", layer="overlay", subject="export_v2.aqft_overlay.design_plan",
              run=_refuses(lambda: __import__("export_v2.aqft_overlay", fromlist=["x"]).design_plan(
                  __import__("export_v2.aqft_overlay", fromlist=["x"]).parse_driver(DRIVER), {"step2": CAT_STEP}, True)),
              freed=r"^R:aqft-catalytic-step: an approximate-QFT driver beside the catalytic phase-product step",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="design_plan returns a plan that carries the step"),
    CallShape(id="C2/mapping-aqft-panel-with-phase-steps", row="C2", role="free", layer="pricing", subject="export_v2.mapping.ranked_price_of",
              run=_refuses(lambda: __import__("export_v2.mapping", fromlist=["x"]).ranked_price_of({"aqft": {"design": {"phaseSteps": [1]}}})),
              freed=r"^R:aqft-catalytic-step: an aqft driver price never carries catalytic phase-product steps",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="ranked_price_of ranks a driver panel that carries phase steps"),
    CallShape(id="C2/overlay-driver-role-family-stacked", row="C2", role="keep", layer="overlay", subject="export_v2.aqft_overlay.design_plan",
              run=_refuses(lambda: __import__("export_v2.aqft_overlay", fromlist=["x"]).design_plan(
                  __import__("export_v2.aqft_overlay", fromlist=["x"]).parse_driver(DRIVER),
                  {"work": {"backend": "catalytic", "target": "exact"}}, True)),
              freed=r"R:aqft-stacked", note="a designed family on a role the driver builds is the same transform built twice: stays refused (RULE-119)"),
    CallShape(id="C2/intake-rs-step-beside-reference-driver", row="C2", role="neighbour", layer="intake", subject="intake_v2.check_aqft_beside",
              run=_refuses(lambda: __import__("intake_v2").check_aqft_beside({**_ref_driver_doc(), "submitted_full_run": _full_run(
                  qft={"scratch": {"rotation_backend": "ross_selinger"}})})),
              note="the explicit Ross-Selinger backend beside the driver is accepted today"),
)

# ============================================================================================================== C3 RULE-113 (no gate branch: intake binder + overlay)
_C3_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here',
             "pricing": 'priced after this layer; not evaluated here'}
_C3_FREED = r"R:catalytic-step-primitive"
_add(
    CallShape(id="C3/intake-catalytic-step2-beside-b2", row="C3", role="free", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_measured_doc(), submitted_primitive=B2_SEL, submitted_full_run=_full_run(phase_product={"step2": CAT_STEP}))),
              freed=_C3_FREED, blind_layers=_C3_BLIND, after="intake accepts a catalytic Step 2 beside catalyticB2: the step wins its sites, B2 owns the rest"),
    CallShape(id="C3/intake-catalytic-step4-beside-b2", row="C3", role="free", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_measured_doc(), submitted_primitive=B2_SEL, submitted_full_run=_full_run(phase_product={"step4": CAT_STEP}))),
              freed=_C3_FREED, blind_layers=_C3_BLIND, after="same, Step 4"),
    CallShape(id="C3/intake-catalytic-steps-1-5-beside-b2", row="C3", role="free", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_measured_doc(), submitted_primitive=B2_SEL,
                                           submitted_full_run=_full_run(phase_product={"step1": CAT_STEP, "step5": CAT_STEP}))),
              freed=_C3_FREED, blind_layers=_C3_BLIND, after="same, two steps"),
    CallShape(id="C3/overlay-catalytic-step2-beside-b2-measured", row="C3", role="free", layer="overlay", subject="export_v2.full_board_primitive.project_reference",
              run=_refuses(lambda: __import__("export_v2.full_board_primitive", fromlist=["x"]).project_reference(
                  _ctx()[1], _ctx()[2], B2_SEL, design={"step2": CAT_STEP}, measured=True)),
              freed=r"^R:catalytic-step-primitive: catalyticB2 with the catalytic phase-product step\(s\) \['step2'\]", blind_layers=_C3_BLIND,
              after="a composer prices B2 with the step's parts removed from the site set (fbp.project_reference itself stays the old oracle)"),
    CallShape(id="C3/overlay-catalytic-steps-1-5-beside-b2-coherent", row="C3", role="free", layer="overlay", subject="export_v2.full_board_primitive.project_reference",
              run=_refuses(lambda: __import__("export_v2.full_board_primitive", fromlist=["x"]).project_reference(
                  _ctx()[1], _ctx()[2], B2_SEL, design={"step1": CAT_STEP, "step5": CAT_STEP}, measured=False)),
              freed=r"^R:catalytic-step-primitive: catalyticB2 with the catalytic phase-product step\(s\) \['step1', 'step5'\]", blind_layers=_C3_BLIND,
              after="same on the coherent reference run"),
    CallShape(id="C3/intake-catalytic-step-beside-adaptive-b3", row="C3", role="keep", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_measured_doc(), submitted_primitive=B3_SEL, submitted_full_run=_full_run(phase_product={"step2": CAT_STEP}))),
              freed=_C3_FREED, note="adaptiveB3 stays refused (RULE-129): narrowing catalyticStepPrimitive to `p != .adaptiveB3` keeps this pair out"),
    CallShape(id="C3/intake-method-step-beside-b2", row="C3", role="neighbour", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_measured_doc(), submitted_primitive=B2_SEL, submitted_full_run=_full_run(phase_product={"step2": {"backend": "fallback"}}))),
              note="a synthesis-method step beside B2 is accepted today"),
    CallShape(id="C3/intake-rs-step-beside-b2", row="C3", role="neighbour", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_measured_doc(), submitted_primitive=B2_SEL, submitted_full_run=_full_run(phase_product={"step2": {"backend": "ross_selinger"}}))),
              note="the explicit Ross-Selinger step beside B2 is accepted by the binder today (the Lean printer drops that line: row H6)"),
    CallShape(id="C3/intake-cma-leaf-beside-catalytic-step", row="C3", role="neighbour", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _leaf_beside(submitted_phase_leaf=_leaf_sel(form="cma", max_error="25e-5"),
                                                submitted_full_run=_full_run(phase_product={"step2": CAT_STEP}))),
              note="a cma leaf beside a catalytic step ('one method per site, step override keeps its own max_error') is accepted today"),
)

# ============================================================================================================== C4 call shapes
_C4_CALL_BLIND = {"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'}
_add(
    CallShape(id="C4/intake-global-method-beside-reference-driver", row="C4", role="free", layer="intake", subject="intake_v2.check_aqft_beside",
              run=_refuses(lambda: __import__("intake_v2").check_aqft_beside({**_ref_driver_doc(), "submitted_full_run": _full_run(synthesis={"global": "fallback"})})),
              freed=r"^R:aqft-synthesis: an approximate-QFT driver beside a synthesis method", blind_layers=_C4_CALL_BLIND,
              after="intake accepts the global method beside the reference driver (expected T on the driver-patched census)"),
    CallShape(id="C4/intake-step-method-beside-reference-driver", row="C4", role="free", layer="intake", subject="intake_v2.check_aqft_beside",
              run=_refuses(lambda: __import__("intake_v2").check_aqft_beside({**_ref_driver_doc(), "submitted_full_run": _full_run(
                  phase_product={"step5": {"backend": "mixed_fallback"}})})),
              freed=r"^R:aqft-synthesis", blind_layers=_C4_CALL_BLIND, after="same, a Step 5 method"),
    CallShape(id="C4/intake-family-method-beside-reference-driver", row="C4", role="free", layer="intake", subject="intake_v2.check_aqft_beside",
              run=_refuses(lambda: __import__("intake_v2").check_aqft_beside({**_ref_driver_doc(), "submitted_full_run": _full_run(
                  qft={"scratch": {"rotation_backend": "direct"}})})),
              freed=r"^R:aqft-synthesis", blind_layers=_C4_CALL_BLIND, after="same, a family method on a role the driver does not build"),
    CallShape(id="C4/mapping-aqft-panel-with-expected", row="C4", role="free", layer="pricing", subject="export_v2.mapping.ranked_price_of",
              run=_refuses(lambda: __import__("export_v2.mapping", fromlist=["x"]).ranked_price_of({"aqft": {}, "expected": {}})),
              freed=r"^an aqft driver price is never on one panel with a full-board primitive or an expected price",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="ranked_price_of ranks a driver panel that carries an expected block"),
    CallShape(id="C4/request-method-beside-reference-driver", row="C4", role="free", layer="request", subject="export_v2.request._build_request",
              run=_refuses(lambda: _request(fallback={"global": "fallback"}, aqft=DRIVER)),
              freed=r"^an aqft driver on the reference multiplication is priced without a hybrid, a primitive",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'}, after="the request builder takes a reference driver beside a method"),
    CallShape(id="C4/request-rotations-leaf-beside-reference-driver", row="C4", role="free", layer="request", subject="export_v2.request._build_request",
              run=_refuses(lambda: _request(leaf=_leaf_sel(form="rotations", method="fallback"), aqft=DRIVER)),
              freed=r"^R:leaf-aqft: a PhaseProduct leaf is not priced beside an approximate-QFT driver on the reference multiplication",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'}, after="the request builder takes a rotations leaf beside the reference driver (RULE-139)"),
    CallShape(id="C4/intake-rotations-leaf-beside-reference-driver", row="C4", role="free", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _leaf_beside(submitted_phase_leaf=_leaf_sel(form="rotations", method="fallback"), submitted_aqft_driver=DRIVER)),
              freed=r"R:leaf-aqft: a rotations PhaseProduct leaf is not priced beside an approximate-QFT driver on the reference multiplication",
              blind_layers={"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'}, after="intake accepts a rotations leaf beside the reference driver"),
    CallShape(id="C4/pricing-rotations-leaf-beside-aqft-view", row="C4", role="free", layer="pricing", subject="export_v2.full_leaf_overlay.project",
              run=_refuses(lambda: (lambda P, full, v: __import__("export_v2.full_leaf_overlay", fromlist=["x"]).project(
                  P, full, {**v, "aqft": {}}, {"form": "rotations", "method": "fallback"}, measured=True))(*_view_measured())),
              freed=r"^R:leaf-aqft: a PhaseProduct leaf beside an approximate-QFT driver is not priced",
              blind_layers={"pricing": 'priced after this layer; not evaluated here'},
              after="full_leaf_overlay prices a rotations leaf on the driver-patched reference census"),
    CallShape(id="C4/intake-family-method-beside-hybrid-driver", row="C4", role="neighbour", layer="intake", subject="intake_v2.compiled_aqft",
              run=_refuses(lambda: __import__("intake_v2").compiled_aqft({**_hyb_driver_doc(), "submitted_full_run": _full_run(synthesis={"global": "fallback"})})),
              note="on the hybrid the driver is the cuts and a method beside it is accepted today (test_hybrid_driver_synthesis)"),
    CallShape(id="C4/intake-adaptive-b3-global-method-beside-driver-doc", row="C4", role="keep", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_ref_driver_doc(), submitted_primitive=B3_SEL, submitted_full_run=_full_run(synthesis={"global": "fallback"}))),
              freed=r"R:exclusive: submittedAqftDriver and submittedPrimitive",
              note="a driver beside any primitive spelling, adaptiveB3 included, stays refused: only catalyticB2 is freed"),
)

# ============================================================================================================== C5 price-time call shapes (mapping / pricing / request)
_C5_PRICE_BLIND = {"pricing": 'priced after this layer; not evaluated here'}
_add(
    CallShape(id="C5/intake-b2-beside-reference-driver", row="C5", role="free", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_ref_driver_doc(), submitted_primitive=B2_SEL)), freed=r"R:exclusive: submittedAqftDriver and submittedPrimitive",
              blind_layers={"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'},
              after="intake accepts the reference driver beside catalyticB2"),
    CallShape(id="C5/mapping-aqft-panel-with-primitive", row="C5", role="free", layer="pricing", subject="export_v2.mapping.ranked_price_of",
              run=_refuses(lambda: __import__("export_v2.mapping", fromlist=["x"]).ranked_price_of({"aqft": {}, "primitive": {}})),
              freed=r"^an aqft driver price is never on one panel with a full-board primitive or an expected price", blind_layers=_C5_PRICE_BLIND,
              after="ranked_price_of ranks a driver panel that carries a primitive block (the combined panel's own price)"),
    CallShape(id="C5/request-b2-beside-reference-driver", row="C5", role="free", layer="request", subject="export_v2.request._build_request",
              run=_refuses(lambda: _request(full_primitive=B2_SEL, pp_preparation=_prep_words(), aqft=DRIVER)),
              freed=r"^an aqft driver on the reference multiplication is priced without a hybrid, a primitive", blind_layers=_C5_PRICE_BLIND,
              after="the request builder takes a reference driver beside catalyticB2"),
    CallShape(id="C5/request-cma-leaf-beside-reference-driver", row="C5", role="free", layer="request", subject="export_v2.request._build_request",
              run=_refuses(lambda: _request(leaf=_leaf_sel(form="cma", max_error="25e-5"), aqft=DRIVER)),
              freed=r"^R:leaf-aqft: a PhaseProduct leaf is not priced beside an approximate-QFT driver on the reference multiplication",
              blind_layers=_C5_PRICE_BLIND, after="the request builder takes a cma leaf beside the reference driver"),
    CallShape(id="C5/pricing-cma-leaf-beside-aqft-view", row="C5", role="free", layer="pricing", subject="export_v2.full_leaf_overlay.project",
              run=_refuses(lambda: (lambda P, full, v: __import__("export_v2.full_leaf_overlay", fromlist=["x"]).project(
                  P, full, {**v, "aqft": {}}, {"form": "cma", "max_error": "25e-5"}, measured=True))(*_view_measured())),
              freed=r"^R:leaf-aqft: a PhaseProduct leaf beside an approximate-QFT driver is not priced", blind_layers=_C5_PRICE_BLIND,
              after="full_leaf_overlay prices a cma leaf on the driver-patched reference census"),
    CallShape(id="C5/intake-cma-leaf-beside-reference-driver", row="C5", role="free", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _leaf_beside(submitted_phase_leaf=_leaf_sel(form="cma", max_error="25e-5"), submitted_aqft_driver=DRIVER)),
              freed=r"R:leaf-aqft: a cma PhaseProduct leaf is not priced beside an approximate-QFT driver",
              blind_layers={"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'}, after="intake accepts a cma leaf beside the reference driver"),
    CallShape(id="C5/intake-adaptive-b3-beside-reference-driver", row="C5", role="keep", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_ref_driver_doc(), submitted_primitive=B3_SEL)), freed=r"R:exclusive: submittedAqftDriver and submittedPrimitive",
              note="adaptiveB3 beside a driver stays refused: RULE-130 narrows to `p != .adaptiveB3`, not to nothing"),
    CallShape(id="C5/request-b2-and-cma-leaf", row="C5", role="keep", layer="request", subject="export_v2.request._build_request",
              run=_refuses(lambda: _request(leaf=_leaf_sel(form="cma", max_error="25e-5"), full_primitive=B2_SEL, pp_preparation=_prep_words())),
              freed=r"^R:leaf-twice: a PhaseProduct leaf is not priced beside a synthesis primitive", note="RULE-135 on the request: a leaf and B2 stay two assignments"),
    CallShape(id="C5/intake-rotations-leaf-no-driver", row="C5", role="neighbour", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _leaf_beside(submitted_phase_leaf=_leaf_sel(form="cma", max_error="25e-5"))),
              note="a cma leaf with no driver is accepted today"),
    CallShape(id="C5/intake-driver-no-primitive", row="C5", role="neighbour", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_ref_driver_doc())), note="a reference driver with no primitive key is accepted today (the binder is silent)"),
)

# ============================================================================================================== H4 call shapes
def _modmul_leaf_check(modmul):
    return __import__("intake_v2").check_leaf_beside(
        {**_measured_doc(), "submitted_phase_leaf": _leaf_sel(form="cma", max_error="25e-5"),
         "submitted_full_run": _full_run(modmul=modmul)})


_H4_CALL_BLIND = {"pricing": 'priced after this layer; not evaluated here',
                  "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'}
_add(
    CallShape(id="H4/intake-cma-leaf-beside-quotient-stream", row="H4", role="free", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _modmul_leaf_check("quotient_stream")), freed=r"R:leaf-design: a cma PhaseProduct leaf is priced on the reference multiplier",
              blind_layers=_H4_CALL_BLIND, after="intake accepts a cma leaf beside the quotient-stream topology once a topology census exists"),
    CallShape(id="H4/intake-cma-leaf-beside-split-compare", row="H4", role="free", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _modmul_leaf_check("split_compare")), freed=r"R:leaf-design: a cma PhaseProduct leaf is priced on the reference multiplier",
              blind_layers=_H4_CALL_BLIND, after="same, splitCompare"),
    CallShape(id="H4/intake-cma-leaf-beside-reference-modmul", row="H4", role="neighbour", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: _modmul_leaf_check("reference")), note="the reference topology beside a cma leaf is accepted today"),
    CallShape(id="H4/intake-cma-leaf-beside-selective-kick-profile", row="H4", role="keep", layer="intake", subject="intake_v2.check_leaf_beside",
              run=_refuses(lambda: __import__("intake_v2").check_leaf_beside(
                  {**_measured_doc(), "submitted_phase_leaf": _leaf_sel(form="cma", max_error="25e-5"),
                   "submitted_full_run": {"schema": "forshor.full-run-selection/v1", "profile": "split-step4-kicks"}})),
              freed=r"R:leaf-design: a cma PhaseProduct leaf is priced on the reference multiplier",
              note="the kick profiles select splitCompare and a selectiveKick step: H3 is deferred, so they stay refused beside a leaf"),
)

# ============================================================================================================== H6 call shapes
_add(
    CallShape(id="H6/intake-rs-step-beside-b2", row="H6", role="neighbour", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_measured_doc(), submitted_primitive=B2_SEL, submitted_full_run=_full_run(phase_product={"step4": {"backend": "ross_selinger"}}))),
              note="the intake binder accepts an explicit Ross-Selinger step beside B2 today: RULE-140 is a gate (and Lean printer) refusal only"),
    CallShape(id="H6/intake-adaptive-b3-source-with-rs-step", row="H6", role="keep", layer="intake", subject="intake_v2.full_board_primitive_declared",
              run=_refuses(lambda: __import__("intake_v2").full_board_primitive_declared(_lean_source(
                  _MEASURED_LINE, _B3_LINE, "def submittedFullRunDesign : Shor.FullRunDesign :=\n  { step2 := some .rossSelinger }"))),
              freed=r"R:exclusive: submittedPrimitive := \.adaptiveB3 is not accepted on the full order-finding board",
              note="adaptiveB3 with an explicit RS step stays refused by name: RULE-140 frees catalyticB2 / the uniform leaf only"),
)

# ============================================================================================================== H7 (no gate refusal: library seam; the live path accepts)
_H7_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": 'priced after this layer; not evaluated here'}


def _fbp_expected(method, primitive="catalyticB2"):
    from export_v2 import full_board_primitive as fbp
    eng, P, full = _ctx()
    prim = fbp.project_reference(P, full, B2_SEL, measured=True)
    prim = dict(prim, primitive=primitive)
    view = {"primitive": prim, "T": full["T"], "qubits_peak": full["qubits_peak"]}
    return fbp.expected_with(P, full, view, {"global": method})


def _live_b2_global(method):
    from export_v2 import pricing
    eng, _P, _full = _ctx()
    P = eng.library.sto_reference_policies()[eng.tables.PAIR]
    return pricing.price_views(P, "t", "1e-2", ["full"], measured=True, full_primitive=B2_SEL, fallback={"global": method})


_add(
    CallShape(id="H7/overlay-b2-global-fallback", row="H7", role="free", layer="overlay", subject="export_v2.full_board_primitive.expected_with",
              run=_refuses(lambda: _fbp_expected("fallback")), freed=r"^R:primitive-global-synthesis: the global synthesis method beside catalyticB2",
              blind_layers=_H7_BLIND, after="the library function prices the global method on the rotations B2 does not kick (as full_leaf_overlay.expected_with does)"),
    CallShape(id="H7/overlay-b2-global-mixed-fallback", row="H7", role="free", layer="overlay", subject="export_v2.full_board_primitive.expected_with",
              run=_refuses(lambda: _fbp_expected("mixed_fallback")), freed=r"^R:primitive-global-synthesis", blind_layers=_H7_BLIND, after="same, mixedFallback"),
    CallShape(id="H7/overlay-b2-global-direct", row="H7", role="free", layer="overlay", subject="export_v2.full_board_primitive.expected_with",
              run=_refuses(lambda: _fbp_expected("direct")), freed=r"^R:primitive-global-synthesis", blind_layers=_H7_BLIND, after="same, direct"),
    CallShape(id="H7/overlay-adaptive-b3-global", row="H7", role="keep", layer="overlay", subject="export_v2.full_board_primitive.expected_with",
              run=_refuses(lambda: _fbp_expected("fallback", primitive="adaptiveB3")), freed=r"^R:primitive-expected: only catalyticB2 is a full-board primitive",
              note="adaptiveB3 beside a global method stays refused (RULE-129)"),
    CallShape(id="H7/pricing-b2-global-fallback-live-path", row="H7", role="neighbour", layer="pricing", subject="export_v2.pricing.price_views",
              run=_refuses(lambda: _live_b2_global("fallback")), note="the live pricing path already accepts catalyticB2 + a global method (~3 s, one engine pricing)"),
    CallShape(id="H7/intake-b2-global-method", row="H7", role="neighbour", layer="intake", subject="intake_v2.check_full_board_primitive_beside",
              run=_refuses(lambda: _beside(_measured_doc(), submitted_primitive=B2_SEL, submitted_full_run=_full_run(synthesis={"global": "mixed_fallback"}))),
              note="the intake binder accepts B2 beside a global method today"),
)
TEXT_SHAPES += [
    TextShape(id="H7/b2-synthesis-global", row="H7", role="neighbour", body=design('synthesis := some .fallback', B2), boards=PP,
              note="catalyticB2 beside the global synthesis method: the source gate admits it today (R:primitive-global-synthesis has no gate branch)"),
    TextShape(id="H7/b2-hybrid-synthesis-global", row="H7", role="neighbour", body=design('synthesis := some .direct', HYBRID, B2), boards=PP,
              note="same on the hybrid: admitted today"),
]

# ============================================================================================================== K-129 adaptiveB3 / R:exclusive
_add(
    CallShape(id="K-129/intake-adaptive-b3-source", row="K-129", role="keep", layer="intake", subject="intake_v2.full_board_primitive_declared",
              run=_refuses(lambda: __import__("intake_v2").full_board_primitive_declared(_lean_source(_MEASURED_LINE, _B3_LINE))),
              freed=r"R:exclusive: submittedPrimitive := \.adaptiveB3 is not accepted on the full order-finding board",
              note="RULE-129: adaptiveB3's T is an expected count and it is not accepted on full runs; the source form is refused by name"),
    CallShape(id="K-129/intake-adaptive-b3-binding", row="K-129", role="keep", layer="intake", subject="intake_v2.check_full_board_primitive_binding",
              run=_refuses(lambda: __import__("intake_v2").check_full_board_primitive_binding({"submitted_primitive": dict(B3_SEL)}, "catalyticB2")),
              freed=r"R:exclusive", note="the compiled adaptive-b3 selector is refused by name against a catalyticB2 declaration"),
    CallShape(id="K-129/overlay-adaptive-b3-project-reference", row="K-129", role="keep", layer="overlay", subject="export_v2.full_board_primitive.project_reference",
              run=_refuses(lambda: __import__("export_v2.full_board_primitive", fromlist=["x"]).project_reference(_ctx()[1], _ctx()[2], B3_SEL, measured=True)),
              freed=r"^R:exclusive: adaptiveB3 on the full order-finding board", note="the full-board projection refuses adaptiveB3 by name"),
    CallShape(id="K-129/pricing-expected-primitive-panel", row="K-129", role="keep", layer="pricing", subject="export_v2.mapping.ranked_price_of",
              run=_refuses(lambda: __import__("export_v2.mapping", fromlist=["x"]).ranked_price_of({"T": 2.0, "primitive": {
                  "T": 1.0, "tKind": "expectedAdaptive", "rankedTKind": "expectedAdaptive", "tExpectedAdaptive": 1.0, "tDeterministic": None}})),
              freed=r"^R:exclusive: an expected-T primitive \(adaptiveB3\)", note="a well-formed expected-T primitive block is refused when ranked"),
    CallShape(id="K-129/intake-b2-source", row="K-129", role="neighbour", layer="intake", subject="intake_v2.full_board_primitive_declared",
              run=_refuses(lambda: __import__("intake_v2").full_board_primitive_declared(_lean_source(_MEASURED_LINE, _B2_LINE))),
              note="catalyticB2 in the shipped form is recognised and accepted today"),
)

# ============================================================================================================== K-135 / K-133 / K-134 / K-142 call controls
def _parse_leaf(**keys):
    from export_v2 import phase_leaf as L
    return L.parse_leaf(_leaf_doc(**keys))


def _leaf_of(**value):
    from export_v2 import phase_leaf as L
    return L.leaf_of_selection(_leaf_sel(**value))


def _cma_inputs(shapes=None):
    shapes = shapes or {(10, 10): 5625}
    return {"shapes": shapes, "rotationFraction": Fraction(1, 2), "deltaExact": Fraction(1, 100), "TBase": 16375488,
            "rotations": sum((a + b) * m for (a, b), m in shapes.items()),
            "leafCosts": {s: (1600 * (s[0] * s[1]) // 100, 1824 * (s[0] * s[1]) // 100) for s in shapes}, "liveBase": 4096,
            "paths": [{"tablePeak": 712, "parentExtra": 110, "leafProducts": 2 * s[0], "leafHold": 4 * s[0] + 1} for s in shapes],
            "rate": lambda m, eps: 100.0, "prepT": lambda W, prep: 50.0 * (W - 3) + 1}


_add(
    CallShape(id="K-135/overlay-leaf-and-b2-selectors", row="K-135", role="keep", layer="overlay", subject="export_v2.phase_leaf.parse_leaf",
              run=_refuses(lambda: _parse_leaf(submitted_phase_leaf=_leaf_sel(form="rotations", method="fallback"), submitted_primitive=B2_SEL)),
              freed=r"^R:leaf-twice: the document carries both submitted_primitive and submitted_phase_leaf",
              note="RULE-135: a compiled document naming a leaf and the B2 selector is refused"),
    CallShape(id="K-135/pricing-leaf-beside-primitive-view", row="K-135", role="keep", layer="pricing", subject="export_v2.full_leaf_overlay.project",
              run=_refuses(lambda: (lambda P, full, v: __import__("export_v2.full_leaf_overlay", fromlist=["x"]).project(
                  P, full, {**v, "primitive": {}}, {"form": "rotations", "method": "fallback"}, measured=True))(*_view_measured())),
              freed=r"^R:leaf-twice: a PhaseProduct leaf beside a full-board primitive", note="RULE-135 at the leaf pricer"),
    CallShape(id="K-135/request-leaf-and-b2", row="K-135", role="keep", layer="request", subject="export_v2.request._build_request",
              run=_refuses(lambda: _request(leaf=_leaf_sel(form="rotations", method="fallback"), full_primitive=B2_SEL, pp_preparation=_prep_words())),
              freed=r"^R:leaf-twice: a PhaseProduct leaf is not priced beside a synthesis primitive", note="RULE-135 at the request builder"),
    CallShape(id="K-135/overlay-uniform-selector-alone", row="K-135", role="neighbour", layer="overlay", subject="export_v2.phase_leaf.parse_leaf",
              run=_refuses(lambda: _parse_leaf(submitted_primitive=B2_SEL)), note="the legacy B2 selector alone is the uniform leaf and parses today"),
    CallShape(id="K-133/overlay-cma-rest-without-bits", row="K-133", role="keep", layer="overlay", subject="export_v2.phase_leaf.leaf_of_selection",
              run=_refuses(lambda: _leaf_of(form="cma", max_error="1e-3", rest="fallback")), freed=r"^R:leaf-rest: a cma leaf names `rest` without `max_leaf_bits`",
              note="RULE-133: rest is the method of the leaves wider than the cutoff, so it needs one"),
    CallShape(id="K-133/overlay-cma-price-rest-without-bits", row="K-133", role="keep", layer="overlay", subject="export_v2.pp_cma.price_from_inputs",
              run=_refuses(lambda: __import__("export_v2.pp_cma", fromlist=["x"]).price_from_inputs(_cma_inputs(), "1e-3", None, "fallback", w_range=(4, 64))),
              freed=r"R:cma-rest", note="RULE-133 at the PhaseProduct-board price"),
    CallShape(id="K-133/overlay-cma-bits-with-rest", row="K-133", role="neighbour", layer="overlay", subject="export_v2.phase_leaf.leaf_of_selection",
              run=_refuses(lambda: _leaf_of(form="cma", max_error="1e-3", max_leaf_bits=24, rest="fallback")), note="rest beside a cutoff parses today"),
    CallShape(id="K-134/overlay-cma-bits-zero", row="K-134", role="keep", layer="overlay", subject="export_v2.phase_leaf.leaf_of_selection",
              run=_refuses(lambda: _leaf_of(form="cma", max_error="1e-3", max_leaf_bits=0)),
              freed=r"^R:leaf-max-leaf-bits: a cma leaf's max_leaf_bits 0 must be at least 1", note="RULE-134: (some 0) is a vacuous claim"),
    CallShape(id="K-134/overlay-cma-price-cutoff-zero", row="K-134", role="keep", layer="overlay", subject="export_v2.pp_cma.price_from_inputs",
              run=_refuses(lambda: __import__("export_v2.pp_cma", fromlist=["x"]).price_from_inputs(_cma_inputs(), "1e-3", 0, "ross_selinger", w_range=(4, 64))),
              freed=r"R:cma-cutoff", note="RULE-134 at the PhaseProduct-board price"),
    CallShape(id="K-142/overlay-cma-ceiling-is-the-pool", row="K-142", role="keep", layer="overlay", subject="export_v2.pp_cma.price_from_inputs",
              run=_refuses(lambda: __import__("export_v2.pp_cma", fromlist=["x"]).price_from_inputs(_cma_inputs(), "5e-3", None, "ross_selinger", w_range=(4, 64))),
              freed=r"R:cma-budget", note="RULE-142: a ceiling equal to the whole pool (5e-3 at delta 1e-2) leaves no budget (semantic, kept); the source gate admits the declaration"),
    CallShape(id="K-142/overlay-divide-ceiling-above-pool", row="K-142", role="keep", layer="overlay", subject="export_v2.pp_cma.divide",
              run=_refuses(lambda: __import__("export_v2.pp_cma", fromlist=["x"]).divide(Fraction(1, 200), Fraction(6, 1000), 100)),
              freed=r"R:cma-budget", note="RULE-142: a ceiling above the pool"),
    CallShape(id="K-142/overlay-cma-ceiling-below-pool", row="K-142", role="neighbour", layer="overlay", subject="export_v2.pp_cma.price_from_inputs",
              run=_refuses(lambda: __import__("export_v2.pp_cma", fromlist=["x"]).price_from_inputs(_cma_inputs(), "1e-3", None, "ross_selinger", w_range=(4, 64))),
              note="a ceiling below the pool prices today"),
)
