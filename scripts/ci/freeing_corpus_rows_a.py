"""Freed-shape corpus, row group A: A1 A2 B1 B2 B3-A H5 E1 E3 and the keep controls K-118 K-119 K-120 K-E2 K-107 (WS-V S2a).

`TEXT_SHAPES` are Lean bodies crossed with boards x headers; `CALL_SHAPES` are calls into pure-Python layers below the gate. See
`freeing_corpus.py` for the contract. Every shape was run at the base commit 3fb02c0 (`freeing_corpus.py show <id>`).

Layout of the module: text shapes first (A1, A2, E1, H5), then the call shapes (B1, B2, B3-A, E3, A2/H5 below the gate, the keep
controls). Rows B1, B2, B3-A and E3 have no gate refusal, so their free shapes are calls. Every call imports its layer inside
`run()` (the framework puts the repo and `evaluation/export_v2/pytests` on `sys.path`), so importing this module needs no engine.
"""
from freeing_corpus import CallShape, TextShape                      # noqa: F401
from source_gate_surface import _DESIGN, _MEASURED                    # the main corpus' own templates

HYBRID = 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
CUTS = 'def submittedHybridApproxCT : Shor.HybridApproxCT := { wide := some 85 }\n'
CEILING = '⟨1, 3, by decide, by decide, by decide⟩'
CAT = f'(.catalytic {CEILING})'


def hybrid_design(fields, cuts=False):
    """measured readout + hybrid (+ cuts) + a full-run design: the layout every A-row shape shares (so twins are line-aligned)."""
    return _MEASURED + HYBRID + (CUTS if cuts else '') + _DESIGN.format(fields)


def reference_design(fields):
    """measured readout + a full-run design on the reference multiplication (the scratch comparator)."""
    return _MEASURED + _DESIGN.format(fields)


def leaf_design(leaf, fields, cuts=False):
    """measured readout + hybrid (+ cuts) + a PhaseProduct leaf + a full-run design (every H5 shape; twins keep the layout)."""
    return _MEASURED + HYBRID + (CUTS if cuts else '') + f'def submittedPhaseLeaf : Shor.PhaseLeaf := {leaf}\n' + _DESIGN.format(fields)


# ------------------------------------------------------------------------------------------------------------ A1 RULE-110
_A1_FREED = r"catalytic phase-product step \(`step[125]"      # the refusal Lean's comparatorCatalyticStep names for steps 1/2/5
_A1_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": 'priced after this layer; not evaluated here'}

TEXT_SHAPES = [
    TextShape(id="A1/step1-catalytic-hybrid", row="A1", role="free", body=hybrid_design(f'step1 := some {CAT}'),
              twin=hybrid_design('step1 := some .fallback'), freed=_A1_FREED, blind_layers=_A1_BLIND,
              after="gate accepts: catalytic step 1 beside the HRS-PP-hybrid (steps 1/2/5 are the reference macros)"),
    TextShape(id="A1/step5-catalytic-hybrid", row="A1", role="free", body=hybrid_design(f'step5 := some {CAT}'),
              twin=hybrid_design('step5 := some .fallback'), freed=_A1_FREED, blind_layers=_A1_BLIND,
              after="gate accepts: catalytic step 5 beside the hybrid"),
    TextShape(id="A1/step2-step5-catalytic-hybrid", row="A1", role="free",
              body=hybrid_design(f'step2 := some {CAT}, step5 := some {CAT}'),
              twin=hybrid_design('step2 := some .fallback, step5 := some .fallback'), freed=_A1_FREED, blind_layers=_A1_BLIND,
              after="gate accepts: two catalytic steps (1/2/5) beside the hybrid"),
    TextShape(id="A1/step2-catalytic-cuts-hybrid", row="A1", role="free", body=hybrid_design(f'step2 := some {CAT}', cuts=True),
              twin=hybrid_design('step2 := some .fallback', cuts=True), freed=_A1_FREED, blind_layers=_A1_BLIND,
              after="gate accepts: catalytic step 2 beside the hybrid with its approximate-CT cuts (one ledger holds steps + cuts)"),
    TextShape(id="A1/step1-step2-step5-catalytic-hybrid", row="A1", role="free",
              body=hybrid_design(f'step1 := some {CAT}, step2 := some {CAT}, step5 := some {CAT}'),
              twin=hybrid_design('step1 := some .fallback, step2 := some .fallback, step5 := some .fallback'), freed=_A1_FREED,
              blind_layers=_A1_BLIND, after="gate accepts: catalytic steps 1, 2 and 5 together beside the hybrid"),
    TextShape(id="A1/step1-catalytic-comparator-family-hybrid", row="A1", role="free",
              body=hybrid_design(f'comparator := some ⟨.catalytic, .exact⟩, step1 := some {CAT}'),
              twin=hybrid_design('comparator := some ⟨.catalytic, .exact⟩, step1 := some .fallback'), freed=_A1_FREED,
              blind_layers=dict(_A1_BLIND, **{"pricing": 'priced after this layer; not evaluated here'}),
              after="gate accepts: a catalytic step 1 beside the hybrid with a catalytic comparator family"),
    # controls: step 4 stays refused (the macro names the scratch comparator's work x scratch product the hybrid removes)
    TextShape(id="A1/step4-catalytic-hybrid", row="A1", role="keep", body=hybrid_design(f'step4 := some {CAT}'),
              freed=r"catalytic phase-product step \(`step4", note="step 4 stays refused before and after (RULE-110 narrowed)"),
    TextShape(id="A1/step2-step4-catalytic-hybrid", row="A1", role="keep",
              body=hybrid_design(f'step2 := some {CAT}, step4 := some {CAT}'), freed=r"catalytic phase-product step \(`step[24]",
              note="a design that also names step 4 stays refused (the base text names step2, the first match; after the freeing "
                   "it names step4: a text change, never an acceptance)"),
    # neighbours: step METHODS on steps 1/2/5 beside the hybrid (admitted today), distinct from the main corpus' own body
    TextShape(id="A1/step1-step5-methods-hybrid", row="A1", role="neighbour",
              body=hybrid_design('step1 := some .direct, step5 := some .mixedFallback'),
              note="admitted today and after: step methods on steps 1 and 5 beside the hybrid"),
    TextShape(id="A1/step-catalytic-reference", row="A1", role="neighbour", body=reference_design(f'step1 := some {CAT}, step5 := some {CAT}'),
              note="admitted today and after: catalytic steps 1 and 5 on the reference multiplication (the scratch comparator)"),

    # ------------------------------------------------------------------------------------------------ A2 RULE-114
    # a Step 4 synthesis method beside the hybrid is refused by name (`_STEP4_METHOD`); the twin puts the method on step 5.
    TextShape(id="A2/step4-fallback-hybrid", row="A2", role="free", body=hybrid_design('step4 := some .fallback'),
              twin=hybrid_design('step5 := some .fallback'), freed=r"synthesis method on Step 4",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a fallback method on the hybrid's own Step 4 products, priced as an expected T"),
    TextShape(id="A2/step4-mixed-fallback-hybrid", row="A2", role="free", body=hybrid_design('step4 := some .mixedFallback'),
              twin=hybrid_design('step5 := some .mixedFallback'), freed=r"synthesis method on Step 4",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a mixed-fallback method on the hybrid's Step 4"),
    TextShape(id="A2/step4-direct-hybrid-cuts", row="A2", role="free", body=hybrid_design('step4 := some .direct', cuts=True),
              twin=hybrid_design('step5 := some .direct', cuts=True), freed=r"synthesis method on Step 4",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a direct (table) method on Step 4 beside the hybrid with approximate-CT cuts"),
    TextShape(id="A2/step2-step4-methods-hybrid", row="A2", role="free",
              body=hybrid_design('step2 := some .mixedFallback, step4 := some .fallback'),
              twin=hybrid_design('step2 := some .mixedFallback, step5 := some .fallback'), freed=r"synthesis method on Step 4",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: methods on Step 2 and on Step 4 beside the hybrid"),
    TextShape(id="A2/step4-direct-global-synthesis-hybrid", row="A2", role="free",
              body=hybrid_design('synthesis := some .fallback, step4 := some .direct'),
              twin=hybrid_design('synthesis := some .fallback, step5 := some .direct'), freed=r"synthesis method on Step 4",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a global method plus a different method on Step 4 beside the hybrid (one method per site)"),
    TextShape(id="A2/step4-method-comparator-family-hybrid", row="A2", role="free",
              body=hybrid_design('comparator := some ⟨.catalytic, .exact⟩, step4 := some .mixedFallback'),
              twin=hybrid_design('comparator := some ⟨.catalytic, .exact⟩, step5 := some .mixedFallback'),
              freed=r"synthesis method on Step 4",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a Step 4 method beside the hybrid with a catalytic comparator family"),
    TextShape(id="A2/step4-method-comparator-rotations-hybrid", row="A2", role="free",
              body=hybrid_design('comparatorRotations := some .direct, step4 := some .fallback'),
              twin=hybrid_design('comparatorRotations := some .direct, step5 := some .fallback'),
              freed=r"synthesis method on Step 4",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a Step 4 method beside the hybrid with a method on the comparator family's rotations"),
    # controls: what stays refused next to it
    TextShape(id="A2/step4-catalytic-hybrid", row="A2", role="keep", body=hybrid_design(f'step4 := some {CAT}', cuts=True),
              freed=r"catalytic phase-product step \(`step4", note="a catalytic Step 4 stays refused (RULE-110 keeps step 4)"),
    TextShape(id="A2/step4-selective-kick-hybrid", row="A2", role="keep", body=hybrid_design('step4 := some .selectiveKick'),
              freed=r"selects the non-default full-run design `\{ step4 := some \.selectiveKick \}`",
              note="selectiveKick is a step route the gate refuses by axis (H3 deferred); not the Step 4 method rule"),
    # neighbours: admitted today
    TextShape(id="A2/step4-ross-selinger-hybrid", row="A2", role="neighbour", body=hybrid_design('step4 := some .rossSelinger'),
              note="admitted today and after: the explicit default on Step 4 beside the hybrid (no method)"),
    TextShape(id="A2/step4-method-reference", row="A2", role="neighbour", body=reference_design('step4 := some .fallback'),
              note="admitted today and after: a Step 4 method on the reference multiplication (the scratch comparator has the product)"),

    # ------------------------------------------------------------------------------------------------ E1 RULE-111
    # a catalytic step together with a design-level synthesis method on the reference multiplication; the twin turns the catalytic
    # step into a step method (two methods are admitted). The main corpus holds step2 + dataRotations only.
    TextShape(id="E1/step1-catalytic-step4-method", row="E1", role="free",
              body=reference_design(f'step1 := some {CAT}, step4 := some .fallback'),
              twin=reference_design('step1 := some .fallback, step4 := some .fallback'), freed=r"together with a synthesis method",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a catalytic step 1 with a fallback method on step 4, disjoint ledgers"),
    TextShape(id="E1/step2-catalytic-global-synthesis", row="E1", role="free",
              body=reference_design(f'step2 := some {CAT}, synthesis := some .mixedFallback'),
              twin=reference_design('step2 := some .fallback, synthesis := some .mixedFallback'),
              freed=r"together with a synthesis method",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a catalytic step 2 with the global mixed-fallback method on every other rotation"),
    TextShape(id="E1/step5-catalytic-work-rotations", row="E1", role="free",
              body=reference_design(f'step5 := some {CAT}, workRotations := some .direct'),
              twin=reference_design('step5 := some .fallback, workRotations := some .direct'),
              freed=r"together with a synthesis method",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a catalytic step 5 with a direct method on the work family's rotations"),
    TextShape(id="E1/step4-catalytic-scratch-rotations", row="E1", role="free",
              body=reference_design(f'step4 := some {CAT}, scratchRotations := some .fallback'),
              twin=reference_design('step4 := some .fallback, scratchRotations := some .fallback'),
              freed=r"together with a synthesis method",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a catalytic step 4 with a fallback method on the scratch family's rotations"),
    TextShape(id="E1/step1-step2-catalytic-global-synthesis", row="E1", role="free",
              body=reference_design(f'step1 := some {CAT}, step2 := some {CAT}, synthesis := some .direct'),
              twin=reference_design('step1 := some .fallback, step2 := some .fallback, synthesis := some .direct'),
              freed=r"together with a synthesis method",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: two catalytic steps with the global direct method"),
    TextShape(id="E1/step1-catalytic-data-family-rotations-rs", row="E1", role="free",
              body=reference_design(f'step1 := some {CAT}, dataRotations := some .rossSelinger'),
              twin=reference_design('step1 := some .fallback, dataRotations := some .rossSelinger'),
              freed=r"together with a synthesis method",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here"},
              note="the explicit default (Ross-Selinger) on a family's rotations is refused today by the same gate branch because "
                   "`_synthesis_assignment` matches rossSelinger; it flips only if the branch is lifted wholesale for the reference shapes",
              after="gate accepts: a catalytic step 1 beside the explicit default rotation backend on the data family"),
    # hybrid with A1: the base refusal is A1's own text (the hybrid branch fires first), so these flip only when A1 and E1 are both freed.
    TextShape(id="E1/hybrid-step1-catalytic-global-synthesis", row="E1", role="free",
              body=hybrid_design(f'step1 := some {CAT}, synthesis := some .direct'),
              twin=hybrid_design('step1 := some .fallback, synthesis := some .direct'), freed=_A1_FREED,
              blind_layers=dict(_A1_BLIND, **{"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here"}),
              note="joint with A1: the base text is the RULE-110 refusal; with A1 alone the next refusal is the RULE-111 text "
                   "(`together with a synthesis method`), so the flip needs both rows",
              after="gate accepts: catalytic step 1 beside the hybrid with the global direct method"),
    TextShape(id="E1/hybrid-step2-catalytic-comparator-rotations", row="E1", role="free",
              body=hybrid_design(f'step2 := some {CAT}, comparatorRotations := some .fallback'),
              twin=hybrid_design('step2 := some .fallback, comparatorRotations := some .fallback'), freed=_A1_FREED,
              blind_layers=dict(_A1_BLIND, **{"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here"}),
              note="joint with A1 (see E1/hybrid-step1-catalytic-global-synthesis)",
              after="gate accepts: catalytic step 2 beside the hybrid with a fallback method on the comparator family's rotations"),
    TextShape(id="E1/hybrid-cuts-step5-catalytic-global-synthesis", row="E1", role="free",
              body=hybrid_design(f'step5 := some {CAT}, synthesis := some .mixedFallback', cuts=True),
              twin=hybrid_design('step5 := some .fallback, synthesis := some .mixedFallback', cuts=True), freed=_A1_FREED,
              blind_layers=dict(_A1_BLIND, **{"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here"}),
              note="joint with A1 (see E1/hybrid-step1-catalytic-global-synthesis)",
              after="gate accepts: catalytic step 5 with the global mixed-fallback method beside the hybrid with its cuts"),
    # controls and neighbours
    TextShape(id="E1/step4-catalytic-hybrid-global-synthesis", row="E1", role="keep",
              body=hybrid_design(f'step4 := some {CAT}, synthesis := some .fallback'), freed=r"catalytic phase-product step \(`step4",
              note="step 4 stays refused beside the hybrid whatever the method (RULE-110 keeps step 4)"),
    TextShape(id="E1/step1-two-methods-catalytic-data-family", row="E1", role="neighbour",
              body=reference_design(f'step1 := some {CAT}, data := some ⟨.catalytic, .exact⟩'),
              note="admitted today and after: a catalytic step beside a catalytic QFT family (no method, so RULE-111 does not apply)"),
    TextShape(id="E1/step1-method-step2-method-reference", row="E1", role="neighbour",
              body=reference_design('step1 := some .fallback, step2 := some .direct, synthesis := some .mixedFallback'),
              note="admitted today and after: methods on steps and globally with no catalytic step"),

    # ------------------------------------------------------------------------------------------------ H5 RULE-137
    # a `step4` field beside the hybrid with a rotations or cma leaf (Lean's leafHybridStep4Field). The explicit default
    # (`step4 := some .rossSelinger`) is refused by the same guard, so these flip with H5 alone; the twin moves the field to step 5.
    TextShape(id="H5/step4-rs-hybrid-rotations-leaf", row="H5", role="free",
              body=leaf_design('.rotations .fallback', 'step4 := some .rossSelinger'),
              twin=leaf_design('.rotations .fallback', 'step5 := some .rossSelinger'), freed=r"leafHybridStep4Field",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: an explicit Ross-Selinger Step 4 beside the hybrid and a rotations leaf"),
    TextShape(id="H5/step4-rs-hybrid-cma-leaf", row="H5", role="free",
              body=leaf_design(f'.cma {CEILING}', 'step4 := some .rossSelinger'),
              twin=leaf_design(f'.cma {CEILING}', 'step5 := some .rossSelinger'), freed=r"leafHybridStep4Field",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: an explicit Ross-Selinger Step 4 beside the hybrid and a cma leaf"),
    TextShape(id="H5/step4-rs-hybrid-cma-leaf-bits", row="H5", role="free",
              body=leaf_design(f'.cma {CEILING} (some 8)', 'step4 := some .rossSelinger'),
              twin=leaf_design(f'.cma {CEILING} (some 8)', 'step5 := some .rossSelinger'), freed=r"leafHybridStep4Field",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: an explicit Ross-Selinger Step 4 beside the hybrid and a cma leaf with a leaf-bit cutoff"),
    TextShape(id="H5/step4-rs-hybrid-mixed-leaf-cuts", row="H5", role="free",
              body=leaf_design('.rotations .mixedFallback', 'step4 := some .rossSelinger', cuts=True),
              twin=leaf_design('.rotations .mixedFallback', 'step5 := some .rossSelinger', cuts=True), freed=r"leafHybridStep4Field",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: an explicit Ross-Selinger Step 4 beside the hybrid with cuts and a mixed-fallback rotations leaf"),
    TextShape(id="H5/step2-step4-rs-hybrid-direct-leaf", row="H5", role="free",
              body=leaf_design('.rotations .direct', 'step2 := some .fallback, step4 := some .rossSelinger'),
              twin=leaf_design('.rotations .direct', 'step2 := some .fallback, step5 := some .rossSelinger'),
              freed=r"leafHybridStep4Field",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              after="gate accepts: a step-2 method and an explicit step 4 beside the hybrid and a direct rotations leaf"),
    # joint with A2: a Step 4 METHOD beside the hybrid and a printing leaf. With H5 alone the next refusal is the A2 text.
    TextShape(id="H5/step4-fallback-hybrid-rotations-leaf", row="H5", role="free",
              body=leaf_design('.rotations .direct', 'step4 := some .fallback'),
              twin=leaf_design('.rotations .direct', 'step5 := some .fallback'), freed=r"leafHybridStep4Field",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              note="joint with A2: after H5 alone the gate's next refusal is the Step 4 method rule (`synthesis method on Step 4`), "
                   "so the flip needs both rows; the twin predicts the final state",
              after="gate accepts: a fallback method on the hybrid's Step 4 beside a direct rotations leaf (one method per site)"),
    TextShape(id="H5/step4-mixed-hybrid-cma-leaf", row="H5", role="free",
              body=leaf_design(f'.cma {CEILING}', 'step4 := some .mixedFallback'),
              twin=leaf_design(f'.cma {CEILING}', 'step5 := some .mixedFallback'), freed=r"leafHybridStep4Field",
              blind_layers={"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
                            "pricing": 'priced after this layer; not evaluated here'},
              note="joint with A2 (see H5/step4-fallback-hybrid-rotations-leaf)",
              after="gate accepts: a mixed-fallback method on the hybrid's Step 4 beside a cma leaf"),
    # controls and neighbours
    TextShape(id="H5/step4-catalytic-hybrid-rotations-leaf", row="H5", role="keep",
              body=leaf_design('.rotations .fallback', f'step4 := some {CAT}'), freed=r"leafHybridStep4Field",
              note="a catalytic Step 4 stays refused beside the hybrid (RULE-110 keeps step 4); the base text is the leaf guard's, "
                   "after H5 it is the step-4 catalytic text"),
    TextShape(id="H5/step4-kick-hybrid-cma-leaf", row="H5", role="keep",
              body=leaf_design(f'.cma {CEILING}', 'step4 := some .selectiveKick'), freed=r"R:leaf-design: the full-run design names `selectiveKick`",
              note="a selective kick names its own refusal beside any leaf (leafAttestable; H3 deferred)"),
    TextShape(id="H5/step2-method-hybrid-cma-leaf", row="H5", role="neighbour",
              body=leaf_design(f'.cma {CEILING}', 'step2 := some .fallback'),
              note="admitted today and after: a Step 2 method beside the hybrid and a cma leaf"),
    TextShape(id="H5/step4-rs-hybrid-default-leaf", row="H5", role="neighbour",
              body=leaf_design('.rotations .rossSelinger', 'step4 := some .rossSelinger'),
              note="admitted today and after: the explicit default leaf prints nothing, so a step-4 field beside the hybrid is not "
                   "beside a printing leaf"),
]


# ============================================================================================ CALL SHAPES (below the gate)
# ---- helpers: every import is inside the function so that importing this module needs no engine
_RS_EXACT = {"backend": "ross_selinger", "target": "exact"}
_CAT_EXACT = {"backend": "catalytic", "target": "exact"}


def _approx(backend, max_error="25e-5"):
    return {"backend": backend, "target": "approximate", "max_error": max_error}


def _check_design(design, cutoffs, route=None, readout="measured", cutoff_kwargs=None):
    """`comparator_overlay.check_design` of a design beside the hybrid priced on standardPolicy2 (closed-form census,
    no pricing): the layer where RULE-116/117/125 and the comparator keep controls are refused."""
    import _hybrid_support as S
    from export_v2 import comparator_overlay as co, hybrid_census as hc
    kw = cutoff_kwargs or {}
    cut = hc.Cutoffs(*(cutoffs or ()), **kw) if (cutoffs or kw) else hc.EXACT
    bound = hc.port_binding(S.lp_of(S.sp2("exact")), readout=readout, cutoffs=cut, balanced=True)
    return co.check_design(design, readout, bound, route)


_CO_BLIND_PRICING = ('priced after this layer; not evaluated here')


def _call(shape_id, row, role, run, subject, layer, freed=None, after="", blind=None, note=""):
    return CallShape(id=shape_id, row=row, role=role, run=run, subject=subject, layer=layer, freed=freed, after=after,
                     blind_layers=blind or {}, note=note)


# ------------------------------------------------------------------------------------------------------------ B1 RULE-116
_B1_FREED = r"^R:cmp-approx-stacked"
_B1_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": _CO_BLIND_PRICING}
_CHECK = "comparator_overlay.check_design"

CALL_SHAPES = [
    _call("B1/work-catalytic-exact-t1-cut", "B1", "free",
          lambda: _check_design({"work": _CAT_EXACT}, (85, None, None)), _CHECK, "overlay", _B1_FREED,
          "check_design accepts: the catalytic-exact work family applies to the uncut work member (qft5), the t1 cut stays",
          _B1_BLIND, "the work family is qft1 + qft5; a t1 cut leaves qft5 uncut"),
    _call("B1/work-catalytic-exact-t5-cut", "B1", "free",
          lambda: _check_design({"work": _CAT_EXACT}, (None, None, 85)), _CHECK, "overlay", _B1_FREED,
          "check_design accepts: the catalytic-exact work family applies to the uncut qft1, the t5 cut stays", _B1_BLIND),
    _call("B1/comparator-catalytic-exact-low-cut", "B1", "free",
          lambda: _check_design({"comparator": _CAT_EXACT}, None, cutoff_kwargs={"low": 40}), _CHECK, "overlay", _B1_FREED,
          "check_design accepts: the catalytic-exact comparator family applies to the uncut members, the `low` member cut stays",
          _B1_BLIND),
    _call("B1/comparator-catalytic-exact-wide-cut", "B1", "free",
          lambda: _check_design({"comparator": _CAT_EXACT}, None, cutoff_kwargs={"wide": 85}), _CHECK, "overlay", _B1_FREED,
          "check_design accepts: the catalytic-exact comparator family applies to the four uncut members, the `wide` cut stays",
          _B1_BLIND),
    _call("B1/comparator-catalytic-exact-all-a1-members-cut", "B1", "free",
          lambda: _check_design({"comparator": _CAT_EXACT}, None,
                                cutoff_kwargs={"wide": 85, "carry": 85, "accum": 85, "low": 85}), _CHECK, "overlay", _B1_FREED,
          "check_design accepts: the catalytic-exact comparator family applies to the a = -M member only (all a = 1 members cut)",
          _B1_BLIND, "this is the pair pinned REFUSED by test_member_cuts_and_designs (MEMBERS85 + comparator catalytic exact)"),
    _call("B1/work-data-catalytic-exact-t1-t5-cuts", "B1", "free",
          lambda: _check_design({"work": _CAT_EXACT, "data": _CAT_EXACT}, (85, None, None)), _CHECK, "overlay", _B1_FREED,
          "check_design accepts: catalytic-exact work (on its uncut member) and data families beside a t1 cut", _B1_BLIND),
    # controls: an APPROXIMATE family on a cut family stays refused (the safe subset frees exact/catalytic families only)
    _call("B1/work-catalytic-approx-t1-cut", "B1", "keep",
          lambda: _check_design({"work": _approx("catalytic")}, (85, None, None)), _CHECK, "overlay", _B1_FREED,
          note="an approximate family on a family with a cut member stays refused (RULE-116 narrowed to exact/catalytic families)"),
    _call("B1/work-ross-selinger-approx-t1-cut", "B1", "keep",
          lambda: _check_design({"work": _approx("ross_selinger", "1e-4")}, (85, None, None)), _CHECK, "overlay", _B1_FREED,
          note="an approximate Ross-Selinger band on a family with a cut member stays refused"),
    _call("B1/data-ross-selinger-approx-leading-cut", "B1", "keep",
          lambda: _check_design({"data": _approx("ross_selinger", "1e-4")}, (None, ("leading_bit", 85), None)), _CHECK, "overlay",
          _B1_FREED, note="an approximate band on the cut data slot stays refused"),
    # neighbours: accepted today (disjoint families)
    _call("B1/data-catalytic-exact-t1-cut", "B1", "neighbour",
          lambda: _check_design({"data": _CAT_EXACT}, (85, None, None)), _CHECK, "overlay",
          note="accepted today and after: a family beside a cut on another family"),
    _call("B1/data-catalytic-approx-t1-t5-cuts", "B1", "neighbour",
          lambda: _check_design({"data": _approx("catalytic")}, (85, None, 85)), _CHECK, "overlay",
          note="accepted today and after: an approximate data family beside cuts on the work slots"),

    # ------------------------------------------------------------------------------------------------ B2 RULE-125
    _call("B2/route-b-y-no-family", "B2", "free", lambda: _check_design(None, None, "B-Y"), _CHECK, "overlay",
          r"^R:cmp-route-without-catalytic",
          "check_design accepts: route B-Y for the a = -M member with no catalytic family (comparison row, scaled member only)",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    _call("B2/route-b-ext-data-family", "B2", "free",
          lambda: _check_design({"data": _approx("catalytic")}, None, "B-ext"), _CHECK, "overlay",
          r"^R:cmp-route-without-catalytic", "check_design accepts: route B-ext beside a catalytic data family (no comparator family)",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    _call("B2/route-b-pp-comparator-ross-selinger", "B2", "free",
          lambda: _check_design({"comparator": _RS_EXACT}, None, "B-pp"), _CHECK, "overlay", r"^R:cmp-route-without-catalytic",
          "check_design accepts: route B-pp with an explicit Ross-Selinger comparator family (no catalyst)",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    _call("B2/route-b-y-hybrid-cuts", "B2", "free", lambda: _check_design(None, (85, 85, 85), "B-Y"), _CHECK, "overlay",
          r"^R:cmp-route-without-catalytic", "check_design accepts: route B-Y beside the hybrid's t1/t2/t5 cuts, no family",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    _call("B2/route-b-ext-work-catalytic-exact", "B2", "free",
          lambda: _check_design({"work": _CAT_EXACT}, None, "B-ext"), _CHECK, "overlay", r"^R:cmp-route-without-catalytic",
          "check_design accepts: route B-ext beside a catalytic work family (no comparator family)",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    # the second refusal site: the compiled hybrid block (hybrid_census.bind_compiled_hybrid, :891), on a recorded export with the
    # route key stamped (the export is NOT printed by Lean with a route: edited from the recorded fixtures B and H)
    _call("B2/census-route-b-y-measured-export", "B2", "free", lambda: _bind_with_route("B", "B-Y"),
          "hybrid_census.bind_compiled_hybrid", "overlay", r"^R:cmp-route-without-catalytic",
          "bind_compiled_hybrid accepts the stamped route when the document names no catalytic comparator family",
          {"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here',
           "pricing": 'priced after this layer; not evaluated here'}),
    _call("B2/census-route-b-ext-members-export", "B2", "free", lambda: _bind_with_route("H", "B-ext"),
          "hybrid_census.bind_compiled_hybrid", "overlay", r"^R:cmp-route-without-catalytic",
          "bind_compiled_hybrid accepts route B-ext on an export with member cuts and a catalytic data family",
          {"lean:print": 'uses a document that Lean did not print for this shape; not evaluated here', "pricing": 'priced after this layer; not evaluated here'}),
    # controls: an unknown route and a route name outside the menu stay refused
    _call("B2/route-unknown-b-p", "B2", "keep", lambda: _check_design({"comparator": _CAT_EXACT}, None, "B-P"), _CHECK, "overlay",
          r"^R:cmp-scaled-route", note="a route outside the menu stays refused"),
    _call("B2/route-unknown-c", "B2", "keep", lambda: _check_design({"comparator": _CAT_EXACT}, None, "C"), _CHECK, "overlay",
          r"^R:cmp-scaled-route", note="a route outside the menu stays refused"),
    # neighbours: route beside a catalytic comparator family, and no route
    _call("B2/route-b-y-catalytic-comparator", "B2", "neighbour",
          lambda: _check_design({"comparator": _CAT_EXACT}, None, "B-Y"), _CHECK, "overlay",
          note="accepted today and after: a non-default route beside a catalytic comparator family"),
    _call("B2/route-a-default-no-family", "B2", "neighbour", lambda: _check_design(None, None, "A"), _CHECK, "overlay",
          note="accepted today and after: the default route needs no family"),
    _call("B2/census-no-route-measured-export", "B2", "neighbour", lambda: _bind_with_route("B", None),
          "hybrid_census.bind_compiled_hybrid", "overlay",
          note="accepted today and after: the recorded measured export binds with no route key"),

    # ------------------------------------------------------------------------------------------------ B3-A RULE-117 route A
    _call("B3-A/route-a-catalytic-approx-comparator-cuts", "B3-A", "free",
          lambda: _check_design({"comparator": _approx("catalytic")}, (85, 85, 85), "A"), _CHECK, "overlay", r"^R:cmp-approx-inside",
          "check_design accepts: a banded (approximate catalytic) family on the a = -M member under route A, beside the hybrid cuts",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    _call("B3-A/route-a-catalytic-approx-comparator-exact-ct", "B3-A", "free",
          lambda: _check_design({"comparator": _approx("catalytic")}, None, "A"), _CHECK, "overlay", r"^R:cmp-approx-inside",
          "check_design accepts: a banded family on the a = -M member under route A with the exact CT",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    _call("B3-A/default-route-catalytic-approx-comparator", "B3-A", "free",
          lambda: _check_design({"comparator": _approx("catalytic", "1e-4")}, None), _CHECK, "overlay", r"^R:cmp-approx-inside",
          "check_design accepts: a banded family on the a = -M member with no route key (route A is the default)",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    _call("B3-A/route-a-catalytic-approx-comparator-data-family", "B3-A", "free",
          lambda: _check_design({"comparator": _approx("catalytic"), "data": _CAT_EXACT}, None, "A"), _CHECK, "overlay",
          r"^R:cmp-approx-inside", "check_design accepts: a banded comparator family under route A beside a catalytic-exact data family",
          {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
           "pricing": 'priced after this layer; not evaluated here'}),
    # controls: native stays refused (a Ross-Selinger band is not the catalytic family), and routes B-* are not covered (no bound derived)
    _call("B3-A/route-a-ross-selinger-approx-comparator", "B3-A", "keep",
          lambda: _check_design({"comparator": _approx("ross_selinger", "1e-4")}, None, "A"), _CHECK, "overlay", r"^R:cmp-approx-inside",
          note="a native (Ross-Selinger) approximate comparator family stays refused"),
    _call("B3-A/route-b-y-catalytic-approx-comparator", "B3-A", "keep",
          lambda: _check_design({"comparator": _approx("catalytic")}, None, "B-Y"), _CHECK, "overlay", r"^R:cmp-approx-inside",
          note="routes B-Y/B-ext/B-pp restructure the recursion: no bound derived, the pair stays refused (route A only)"),
    _call("B3-A/route-b-ext-catalytic-approx-comparator", "B3-A", "keep",
          lambda: _check_design({"comparator": _approx("catalytic")}, None, "B-ext"), _CHECK, "overlay", r"^R:cmp-approx-inside",
          note="route B-ext stays refused for an approximate comparator family"),
    # neighbours
    _call("B3-A/route-a-catalytic-exact-comparator", "B3-A", "neighbour",
          lambda: _check_design({"comparator": _CAT_EXACT}, None, "A"), _CHECK, "overlay",
          note="accepted today and after: the exact catalytic comparator family under route A"),
    _call("B3-A/catalytic-approx-data-family-cuts", "B3-A", "neighbour",
          lambda: _check_design({"data": _approx("catalytic")}, (85, None, 85)), _CHECK, "overlay",
          note="accepted today and after: a banded family on the data member (not the a = -M member)"),
]


def _bind_with_route(key, route):
    """`hybrid_census.bind_compiled_hybrid` on recorded export `key` (B or H) with the route key stamped (None: unchanged)."""
    import _hybrid_support as S
    from export_v2 import hybrid_census as hc, readout_overlay
    d = S.doc(key)
    if route is not None:
        d[hc.SCALED_ROUTE_KEY] = route
    return hc.bind_compiled_hybrid(S.template_policy(), d, verifier_pin=readout_overlay.VERIFIER_PIN, lean_source=b"source")


# ------------------------------------------------------------------------------------------------------------ E3 (hybrid + RS)
def _hybrid_sites(design, rotations):
    """`fallback_overlay.sites_of` on the hybrid base priced beside `design` (comparator_overlay.project, measured, exact CT) with
    `rotations` as the split of the compiled selection gives them: the layer where an explicit Ross-Selinger family beside a
    method on a catalytic family is refused (F3 of lane_E)."""
    import _hybrid_support as S
    from export_v2 import comparator_overlay as co, fallback_overlay as fo, hybrid_census as hc
    bound = hc.port_binding(S.lp_of(S.sp2("exact")), readout="measured", cutoffs=hc.EXACT, balanced=True)
    coherent = S.coherent_of("sp2", 1e-2)
    base = co.project(S.sp2("exact"), coherent, bound, design=design)
    return fo.sites_of(coherent, base, rotations, route="hybrid-measured")


_E3_BLIND = {"pricing": 'priced after this layer; not evaluated here'}
_SITES = "fallback_overlay.sites_of"
CALL_SHAPES += [
    _call("E3/comparator-rs-catalytic-comparator-global-method", "E3", "free",
          lambda: _hybrid_sites({"comparator": _CAT_EXACT}, {"comparator": "ross_selinger", "global": "fallback"}), _SITES, "overlay",
          r"^R:fallback-catalytic", "sites_of accepts: an explicit Ross-Selinger comparator family beside the global method; the "
          "catalytic comparator family has no rotation to price", _E3_BLIND,
          "the call builds the hybrid base (comparator_overlay.project, about 0.3 s) before the refusing function"),
    _call("E3/data-rs-catalytic-data-global-method", "E3", "free",
          lambda: _hybrid_sites({"data": _CAT_EXACT}, {"data": "ross_selinger", "global": "mixed_fallback"}), _SITES, "overlay",
          r"^R:fallback-catalytic", "sites_of accepts: an explicit Ross-Selinger data family on a catalytic data family beside the "
          "global method", _E3_BLIND),
    _call("E3/work-rs-banded-work-global-method", "E3", "free",
          lambda: _hybrid_sites({"work": _approx("catalytic")}, {"work": "ross_selinger", "global": "direct"}), _SITES, "overlay",
          r"^R:fallback-catalytic", "sites_of accepts: an explicit Ross-Selinger work family on a catalytic work family beside the "
          "global direct method", _E3_BLIND),
    _call("E3/comparator-rs-catalytic-comparator-step-method", "E3", "free",
          lambda: _hybrid_sites({"comparator": _CAT_EXACT}, {"comparator": "ross_selinger", "step2": "fallback"}), _SITES, "overlay",
          r"^R:fallback-catalytic", "sites_of accepts: an explicit Ross-Selinger comparator family beside a Step 2 method", _E3_BLIND),
    # controls: a REAL method on a catalytic family stays refused (K-E2 below also pins it); neighbours accepted today
    _call("E3/comparator-fallback-catalytic-comparator", "E3", "keep",
          lambda: _hybrid_sites({"comparator": _CAT_EXACT}, {"comparator": "fallback"}), _SITES, "overlay", r"^R:fallback-catalytic",
          note="a real method on a catalytic family stays refused (E2 keep)"),
    _call("E3/comparator-rs-no-design-global-method", "E3", "neighbour",
          lambda: _hybrid_sites(None, {"comparator": "ross_selinger", "global": "fallback"}), _SITES, "overlay",
          note="accepted today and after: an explicit Ross-Selinger comparator family beside the global method on a native family"),
    _call("E3/data-rs-banded-data-global-method", "E3", "neighbour",
          lambda: _hybrid_sites({"data": _approx("ross_selinger", "25e-5")}, {"data": "ross_selinger", "global": "direct"}), _SITES,
          "overlay", note="accepted today and after: an explicit Ross-Selinger family on a banded (not catalytic) family"),
    _call("E3/global-method-catalytic-comparator", "E3", "neighbour",
          lambda: _hybrid_sites({"comparator": _CAT_EXACT}, {"global": "fallback"}), _SITES, "overlay",
          note="accepted today and after: the global method alone beside a catalytic comparator family"),
]


# ------------------------------------------------------------------------------------------------------ A2 below the gate
def _selection(qft=None, **body):
    return {"schema": "forshor.full-run-selection/v1", "design": {"schema": "forshor.design-local/v1", "qft": qft or {}, **body}}


def _split(selection, hybrid):
    from export_v2 import fallback_overlay as fo
    return fo.split_rotations(selection, hybrid=hybrid)


def _coherent_hybrid(**phase_product):
    from intake_v2 import COMPARATOR_LABEL
    sel = {"schema": "forshor.full-run-selection/v1", "design": {"schema": "forshor.design-local/v1", "phase_product": phase_product}}
    return {"schema": "forshor.policy-submission/v1", "submitted_readout": "coherent", "submitted_comparator": COMPARATOR_LABEL,
            "submitted_full_run": sel}


def _coherent_methods(**phase_product):
    import intake_v2
    return intake_v2.check_coherent_hybrid_methods(_coherent_hybrid(**phase_product))


_A2_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "pricing": 'priced after this layer; not evaluated here'}
CALL_SHAPES += [
    _call("A2/split-step4-fallback-hybrid", "A2", "free",
          lambda: _split(_selection(phase_product={"step4": {"backend": "fallback"}}), True), "fallback_overlay.split_rotations",
          "overlay", r"^R:cmp-step4-method", "split_rotations returns the Step 4 method as a site rotation", _A2_BLIND),
    _call("A2/split-step4-mixed-fallback-hybrid", "A2", "free",
          lambda: _split(_selection(phase_product={"step4": {"backend": "mixed_fallback"}, "step2": {"backend": "direct"}}), True),
          "fallback_overlay.split_rotations", "overlay", r"^R:cmp-step4-method",
          "split_rotations returns Step 2 and Step 4 methods beside the hybrid", _A2_BLIND),
    _call("A2/coherent-hybrid-step4-direct", "A2", "free", lambda: _coherent_methods(step4={"backend": "direct"}),
          "intake_v2.check_coherent_hybrid_methods", "intake", r"R:cmp-step4-method",
          "the coherent-hybrid methods gate accepts a Step 4 method", dict(_A2_BLIND, **{
              "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'}),
          "the first refusal is fallback_overlay.strip_document inside intake_v2.fallback_rotations; the gate's own Step 4 sentence "
          "(COHERENT_METHODS_REFUSAL) is behind it"),
    _call("A2/coherent-hybrid-step4-and-step1-methods", "A2", "free",
          lambda: _coherent_methods(step4={"backend": "mixed_fallback"}, step1={"backend": "fallback"}),
          "intake_v2.check_coherent_hybrid_methods", "intake", r"R:cmp-step4-method",
          "the coherent-hybrid methods gate accepts Step 1 and Step 4 methods", dict(_A2_BLIND, **{
              "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here'})),
    _call("A2/split-step4-selective-kick-hybrid-passes-through", "A2", "neighbour",
          lambda: _split(_selection(phase_product={"step4": {"backend": "selective_kick"}}), True),
          "fallback_overlay.split_rotations", "overlay",
          note="accepted today and after (not a method: left for its own converter, which refuses it elsewhere)"),
    _call("A2/split-step2-fallback-hybrid", "A2", "neighbour",
          lambda: _split(_selection(phase_product={"step2": {"backend": "fallback"}}), True), "fallback_overlay.split_rotations",
          "overlay", note="accepted today and after: a Step 2 method beside the hybrid"),
    _call("A2/split-step4-fallback-reference", "A2", "neighbour",
          lambda: _split(_selection(phase_product={"step4": {"backend": "fallback"}}), False), "fallback_overlay.split_rotations",
          "overlay", note="accepted today and after: a Step 4 method on the reference route"),
    _call("A2/coherent-hybrid-step1-step5-methods", "A2", "neighbour",
          lambda: _coherent_methods(step1={"backend": "fallback"}, step5={"backend": "direct"}),
          "intake_v2.check_coherent_hybrid_methods", "intake",
          note="accepted today and after: Step 1 and Step 5 methods beside the coherent hybrid"),
]


# ------------------------------------------------------------------------------------------------------ H5 below the gate
_LEAF_FALLBACK = {"schema": "forshor.phase-leaf/v1", "form": "rotations", "method": "fallback"}
_LEAF_CMA = {"schema": "forshor.phase-leaf/v1", "form": "cma", "max_error": "25e-5", "max_leaf_bits": 24, "rest": "mixed_fallback"}


def _leaf_beside(leaf, comparator=True, **phase_product):
    import intake_v2
    doc = {"schema": "forshor.policy-submission/v1", "submitted_readout": "semiclassical", "bands": [],
           "submitted_phase_leaf": leaf, "submitted_full_run": _selection(phase_product=phase_product)}
    if comparator:
        doc["submitted_comparator"] = intake_v2.COMPARATOR_LABEL
    return intake_v2.check_leaf_beside(doc)


#: the base message is cut at 240 characters by the framework: match its opening
_H5_CALL_FREED = r"R:leaf-design: a \w+ PhaseProduct leaf beside the HRS-PP-hybrid covers the hybrid's own Step 4"
_H5_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here",
             "lean:print": 'uses a document that Lean did not print for this shape; not evaluated here',
             "pricing": 'priced after this layer; not evaluated here'}
CALL_SHAPES += [
    _call("H5/leaf-rotations-step4-method-hybrid", "H5", "free",
          lambda: _leaf_beside(_LEAF_FALLBACK, step4={"backend": "fallback"}), "intake_v2.check_leaf_beside", "intake",
          _H5_CALL_FREED, "check_leaf_beside accepts a step-4 entry beside the hybrid and a rotations leaf", _H5_BLIND,
          "the document needs the A2 relaxation too (a Step 4 method)"),
    _call("H5/leaf-cma-step4-method-hybrid", "H5", "free",
          lambda: _leaf_beside(_LEAF_CMA, step4={"backend": "mixed_fallback"}), "intake_v2.check_leaf_beside", "intake",
          _H5_CALL_FREED, "check_leaf_beside accepts a step-4 entry beside the hybrid and a cma leaf", _H5_BLIND,
          "the document needs the A2 relaxation too (a Step 4 method)"),
    _call("H5/leaf-cma-no-bits-step4-direct-hybrid", "H5", "free",
          lambda: _leaf_beside({"schema": "forshor.phase-leaf/v1", "form": "cma", "max_error": "25e-5"}, step4={"backend": "direct"}),
          "intake_v2.check_leaf_beside", "intake", _H5_CALL_FREED,
          "check_leaf_beside accepts a step-4 entry beside the hybrid and a cma leaf with no leaf-bit cutoff", _H5_BLIND),
    _call("H5/leaf-rotations-step4-catalytic-hybrid", "H5", "keep",
          lambda: _leaf_beside(_LEAF_FALLBACK, step4={"backend": "catalytic", "max_error": "1e-5"}), "intake_v2.check_leaf_beside",
          "intake", _H5_CALL_FREED, note="a catalytic step 4 stays refused beside the hybrid (RULE-110 keeps step 4)"),
    _call("H5/leaf-rotations-step2-method-hybrid", "H5", "neighbour",
          lambda: _leaf_beside(_LEAF_FALLBACK, step2={"backend": "fallback"}), "intake_v2.check_leaf_beside", "intake",
          note="accepted today and after: a step-2 entry beside the hybrid and a rotations leaf"),
    _call("H5/leaf-rotations-step4-method-reference", "H5", "neighbour",
          lambda: _leaf_beside(_LEAF_FALLBACK, comparator=False, step4={"backend": "fallback"}), "intake_v2.check_leaf_beside",
          "intake", note="accepted today and after: a step-4 entry beside a leaf on the reference multiplication"),
]


# ------------------------------------------------------------------------------------------------------ keep controls
def _fold(driver, own=None):
    from export_v2 import aqft_overlay as ao
    doc = {"submitted_comparator": "HRS-PP-hybrid", ao.KEY: {"schema": ao.SCHEMA, **driver}}
    if own is not None:
        doc[ao.APPROX_CT_KEY] = {"schema": ao.APPROX_CT_SCHEMA, **own}
    return ao.fold_into_hybrid(doc)


def _design_plan(driver, design, measured=True):
    from export_v2 import aqft_overlay as ao
    return ao.design_plan(driver, design, measured)


_K_BLIND = {"lean:PolicyCheck": "decided by ForShor's Lean check after this layer; not evaluated here"}
_FOLD = "aqft_overlay.fold_into_hybrid"
CALL_SHAPES += [
    # K-118 RULE-118 R:aqft-hybrid-scratch (the hybrid has no scratch register); the gate admits the text, Lean and the overlay refuse
    _call("K-118/driver-scratch-role-hybrid", "K-118", "keep",
          lambda: _fold({"scratch": {"choice": "directCT", "t": 3}}), _FOLD, "overlay", r"^R:aqft-hybrid-scratch",
          blind=_K_BLIND, note="a driver scratch role beside the hybrid names no transform: SEMANTIC, stays refused"),
    _call("K-118/driver-scratch-and-work-roles-hybrid", "K-118", "keep",
          lambda: _fold({"scratch": {"choice": "arithmeticCT", "t": 9}, "work": {"choice": "directCT", "t": 12}}), _FOLD, "overlay",
          r"^R:aqft-hybrid-scratch", blind=_K_BLIND, note="a scratch role stays refused even beside admitted roles"),
    _call("K-118/driver-work-and-data-roles-hybrid", "K-118", "neighbour",
          lambda: _fold({"work": {"choice": "directCT", "t": 12}, "dataCarry": {"choice": "arithmeticCT", "t": 9}}), _FOLD,
          "overlay", note="accepted today: the work and dataCarry roles fold into the hybrid's cuts"),
    # K-119 RULE-119 R:aqft-stacked: a driver role vs a cut on the same slot, and a driver role vs a design family on its transforms
    _call("K-119/driver-work-and-t5-cut-hybrid", "K-119", "keep",
          lambda: _fold({"work": {"choice": "directCT", "t": 3}}, {"t5": {"cut": "truncated", "t": 9}}), _FOLD, "overlay",
          r"^R:aqft-stacked", blind=_K_BLIND, note="a driver role and a cut on the same slot: one slot, two writers; stays refused"),
    _call("K-119/driver-data-carry-and-t2-cut-hybrid", "K-119", "keep",
          lambda: _fold({"dataCarry": {"choice": "classic", "m": 60}}, {"t2": {"cut": "truncated", "t": 9}}), _FOLD, "overlay",
          r"^R:aqft-stacked", blind=_K_BLIND, note="the data slot version of the same stack"),
    _call("K-119/driver-work-role-and-work-family", "K-119", "keep",
          lambda: _design_plan({"work": ("directCT", 85)}, {"work": _CAT_EXACT}), "aqft_overlay.design_plan", "overlay",
          r"^R:aqft-stacked", blind=_K_BLIND, note="a driver role and a designed family on the same transforms: stays refused"),
    _call("K-119/driver-data-role-and-data-family", "K-119", "keep",
          lambda: _design_plan({"dataCarry": ("classic", 60)}, {"data": _CAT_EXACT}), "aqft_overlay.design_plan", "overlay",
          r"^R:aqft-stacked", blind=_K_BLIND, note="the data family version"),
    _call("K-119/driver-work-role-and-data-family", "K-119", "neighbour",
          lambda: _design_plan({"work": ("directCT", 85)}, {"data": _CAT_EXACT}), "aqft_overlay.design_plan", "overlay",
          note="accepted today: across families they combine"),
    _call("K-119/driver-work-role-and-t2-cut-hybrid", "K-119", "neighbour",
          lambda: _fold({"work": {"choice": "directCT", "t": 12}}, {"t2": {"cut": "truncated", "t": 85}}), _FOLD, "overlay",
          note="accepted today: a driver role and a cut on a different slot"),
    # K-120 RULE-120 R:cmp-scratch-family: every value of a scratch family beside the hybrid
    _call("K-120/scratch-ross-selinger-exact", "K-120", "keep",
          lambda: _check_design({"scratch": _RS_EXACT}, None), _CHECK, "overlay", r"^R:cmp-scratch-family", blind=_K_BLIND,
          note="the hybrid has no scratch register: every value refused, ross_selinger/exact included"),
    _call("K-120/scratch-catalytic-approx-with-data", "K-120", "keep",
          lambda: _check_design({"scratch": _approx("catalytic"), "data": _RS_EXACT}, (85, 85, 85)), _CHECK, "overlay",
          r"^R:cmp-scratch-family", blind=_K_BLIND, note="a scratch family stays refused beside other families and cuts"),
    _call("K-120/scratch-none", "K-120", "keep", lambda: _check_design({"scratch": None}, None, readout="coherent"), _CHECK, "overlay",
          r"^R:cmp-scratch-family", blind=_K_BLIND, note="even a null scratch value is a mention of the family"),
    _call("K-120/scratch-rotations-hybrid", "K-120", "keep",
          lambda: _split(_selection({"scratch": {"rotation_backend": "fallback"}}), True), "fallback_overlay.split_rotations", "overlay",
          r"^R:cmp-scratch-family", blind=_K_BLIND, note="a method on the scratch family's rotations beside the hybrid stays refused"),
    _call("K-120/data-catalytic-exact", "K-120", "neighbour", lambda: _check_design({"data": _CAT_EXACT}, None), _CHECK, "overlay",
          note="accepted today: a data family beside the hybrid"),
    # K-E2 R:fallback-catalytic: a synthesis method on a catalytic QFT family (the family has no rotation to synthesise)
    _call("K-E2/split-data-catalytic-fallback", "K-E2", "keep",
          lambda: _split(_selection({"data": {"backend": "catalytic", "target": "exact", "rotation_backend": "fallback"}}), False),
          "fallback_overlay.split_rotations", "overlay", r"^R:fallback-catalytic", blind=_K_BLIND,
          note="a method on a catalytic family: SEMANTIC (zero rotations), stays refused"),
    _call("K-E2/split-work-catalytic-mixed-hybrid", "K-E2", "keep",
          lambda: _split(_selection({"work": {"backend": "catalytic", "target": "exact", "rotation_backend": "mixed_fallback"}}), True),
          "fallback_overlay.split_rotations", "overlay", r"^R:fallback-catalytic", blind=_K_BLIND,
          note="the same beside the hybrid"),
    _call("K-E2/sites-comparator-fallback-catalytic-family", "K-E2", "keep",
          lambda: _hybrid_sites({"comparator": _CAT_EXACT}, {"comparator": "fallback"}), _SITES, "overlay", r"^R:fallback-catalytic",
          blind=_K_BLIND, note="a real method on a catalytic comparator family, at the pricing seam; the one the E3 fix must keep"),
    _call("K-E2/sites-data-catalytic-mixed-family", "K-E2", "keep",
          lambda: _hybrid_sites({"data": _CAT_EXACT}, {"data": "mixed_fallback"}), _SITES, "overlay", r"^R:fallback-catalytic",
          blind=_K_BLIND, note="a real method on a catalytic data family, at the pricing seam"),
    _call("K-E2/split-data-fallback-no-catalytic", "K-E2", "neighbour",
          lambda: _split(_selection({"data": {"backend": "ross_selinger", "target": "exact", "rotation_backend": "fallback"}}), False),
          "fallback_overlay.split_rotations", "overlay", note="accepted today: a method on a non-catalytic family"),
    # K-107 RULE-107 allowances sum below the pool (R:budget): one shared pool, ledger conservation
    _call("K-107/data-allowance-equals-pool", "K-107", "keep",
          lambda: _check_design({"data": _approx("ross_selinger", "5e-3")}, None), _CHECK, "overlay", r"^R:budget", blind=_K_BLIND,
          note="a single allowance that exhausts the pool (0.005 = half of delta 1e-2) leaves no synthesis budget"),
    _call("K-107/data-work-allowances-sum-to-pool", "K-107", "keep",
          lambda: _check_design({"data": _approx("ross_selinger", "3e-3"), "work": _approx("ross_selinger", "2e-3")}, None), _CHECK,
          "overlay", r"^R:budget", blind=_K_BLIND, note="allowances that sum to the pool are refused, not priced"),
    _call("K-107/data-work-allowances-over-pool", "K-107", "keep",
          lambda: _check_design({"data": _approx("catalytic", "4e-3"), "work": _approx("catalytic", "3e-3")}, None), _CHECK, "overlay", r"^R:budget", blind=_K_BLIND, note="allowances over the pool are refused"),
    _call("K-107/data-work-allowances-below-pool", "K-107", "neighbour",
          lambda: _check_design({"data": _approx("ross_selinger", "2e-3"), "work": _approx("ross_selinger", "1e-3")}, None), _CHECK,
          "overlay", note="accepted today: allowances below the pool"),
]
