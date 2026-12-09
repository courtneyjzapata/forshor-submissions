"""Review dispositions applied to the row modules' shapes at load time (WS-V S2a, after the independent adversarial review).

One auditable table instead of edits scattered over four modules: which control shapes MOVE when a row lands (still refused, other
text), which share a refusal site with a free shape but must stay unchanged, which free shapes are conditional on more than the row's own
edit, shapes that changed role or row, shapes dropped, and tightened `freed` regexes.
"""

#: control shapes whose refusal text moves when the row lands (they stay refused): id -> rows (the first owns the declared text change)
MOVES_WITH = {
    "A1/step2-step4-catalytic-hybrid": ("A1",),
    "E1/step4-catalytic-hybrid-global-synthesis": ("E1", "A1"),
    "H5/step4-catalytic-hybrid-rotations-leaf": ("H5",),
    "C1/b2-driver-hybrid-step4-catalytic": ("C1",),
    "D1/hybrid-step-method-sliced": ("D1",),
    "D5/b2-step-sliced": ("D5",),
    "D3/tree-hybrid-sliced": ("D3",), "D3/tree-sliced-wrong-form": ("D3",), "D3/tree-sliced-twice": ("D3",),
    "D4/ptp-sliced-wrong-form": ("D4",), "D4/ptp-sliced-twice": ("D4",),
    "F2/ptp-leaf-uniform": ("F2",), "F2/ptp-leaf-cma": ("F2",),
    "H4/coherent-cma-leaf-and-topology-design": ("H4",),
}

#: control shapes that share a refusal MESSAGE with a free shape (one refusal site) and must stay exactly as they are
UNCHANGED_BECAUSE = {
    "C4/exponent-rotations-driver": "an approximate-QFT driver is declared (RULE-115 family); G2's freed shapes declare none",
    "G1/coherent-hybrid-scratch-family": "the scratch family is not a hybrid family (it stays refused beside the hybrid); G1 frees steps and the data, work and exponent families",
    "G2/semiclassical-exponent-rotations-and-global": "the readout is semiclassical: exponent rotations stay refused there (RULE-102); G2 frees them on the coherent readout only",
    "G2/coherent-hybrid-scratch-rotations": "scratch rotations are not a hybrid family; G2 frees the exponent family's rotations",
    "K-090/private-semiclassical-readout": "the semiclassical readout is not written in its one shipped form (RULE-090); G1/G2 free designs beside the coherent readout",
    "K-090/untyped-semiclassical-readout": "the semiclassical readout is not written in its one shipped form (RULE-090)",
    "K-090/continued-semiclassical-readout": "the semiclassical readout is not written in its one shipped form (RULE-090)",
    "K-090/semiclassical-readout-with-extra-field": "the semiclassical readout is not written in its one shipped form (RULE-090)",
    "K-102/semiclassical-exponent-rotations-fallback": "exponent rotations beside the SEMICLASSICAL readout (RULE-102); G2 frees them beside the coherent readout",
    "K-102/semiclassical-hybrid-exponent-rotations": "exponent rotations beside the SEMICLASSICAL readout (RULE-102)",
    "K-102/semiclassical-data-and-exponent-rotations": "exponent rotations beside the SEMICLASSICAL readout (RULE-102)",
    "K-102/semiclassical-where-form-exponent-rotations": "exponent rotations beside the SEMICLASSICAL readout (RULE-102)",
}

#: free shapes whose exact counts hold only if more than the row's own edit lands (kept out of the plan's exact patterns)
CONDITIONAL = {
    "E1/step1-catalytic-data-family-rotations-rs": "an explicit Ross-Selinger family rotation is refused today by the same gate branch as a method (`_synthesis_assignment` matches it); the counts hold only if that branch is lifted wholesale for reference shapes",
    "G2/coherent-reference-exponent-rotations": "the twin differs in the readout and the field name (no admitted reference design takes exponentRotations), so the counts extrapolate from the hybrid shape",
}

#: the 257-band shapes: RULE-033's 256-band ceiling is kept (lane I: raising it buys nothing measurable); only the k limit moves
ROLE_KEEP = ("I3/intake-pp-257-bands", "I3/intake-ptp-257-bands", "I3/tree-board-257-bands", "I3/readout-bind-257-bands")

#: id -> (new id, new row): a control that is another row's refusal
RENAME = {"G3/coherent-cma-leaf-and-topology-design": ("H4/coherent-cma-leaf-and-topology-design", "H4")}

#: shapes dropped (their message is the freed text of two rows at different entry points, so it is not a clean control)
DROP = ("D2/aqft-step-sliced",)

#: exact `freed` rewrites: the RULE-110 text names the comparator, so a driver's or another row's step text no longer matches it
FREED_REWRITES = {
    r"catalytic phase-product step \(`step[125]": r"catalytic phase-product step \(`step[125]`\) beside `def submittedComparator",
}

#: free shapes that need ANOTHER row's edit to flip (the next refusal on the text is that row's): id -> rows
JOINT_EXTRA = {
    "G3/coherent-cma-leaf-and-catalytic-step2": ("G1",), "G3/coherent-explicit-cma-leaf-and-work-family": ("G1",),
    "G3/coherent-rotations-leaf-and-data-family": ("G1",), "G3/coherent-mixed-leaf-and-global-method": ("G2",),
}

#: rows whose exact counts need two refusals lifted at once
ROW_REQUIRES = {
    "H4": "the leaf-design token refusal AND the multiplier-topology axis refusal (two stacked refusals in check_full_run_selector); the counts hold only if both are lifted",
}
