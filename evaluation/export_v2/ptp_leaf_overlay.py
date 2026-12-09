"""The PhaseTripleProduct leaf (rule-freeing row F2): `panel["leaf"]` on the `ptp` board, on top of the frozen default view.

A PhaseTripleProduct policy may declare `submittedPhaseLeaf := .rotations m` (ForShor `Submission/PTPLeafRule.lean`,
`ptpLeafForm`): m names the rotation method of the `3w - 2` phase sites of every digital triple-product leaf call. The two
other leaf forms (`uniform`, `cma`) are PhaseProduct constructions and stay refused here (`R:leaf-ptp`); the explicit default
`.rotations .rossSelinger` prints nothing and is omission, as on PhaseProduct. The leaf prices exactly as
`pp_leaf_overlay._rotations` does (that function is imported, not copied): the board prices one 2048-bit triple product at a
generic angle with its own pool `ROTATION_FRACTION * delta` divided over its R rotations, and the method's rate replaces the
engine's Ross-Selinger rate, `T = T_engine + R (rate - tPerRotation_engine)`, an expected T for every method. The panel's own
Q is the board's (ForShor's sandwich-leaf peak formula); the two fallback channels add one measured ancilla while a rotation is
in flight, charged in full: the leaf's Q is the board's Q plus that option's extra qubit.

Everything here is NEW bytes: `pp_leaf_overlay`, `phase_leaf` and `pricing`'s PhaseProduct arm stay as they were. The compiled
document's key is the PhaseProduct leaf's (`phase_leaf.LEAF_KEY`, schema `forshor.phase-leaf/v1`); `parse_leaf` here is the one
reader of it on a `forshor.ptp-*` document (`phase_leaf.parse_leaf` still refuses that, by name).
Fail closed: every refusal is a `phase_leaf.LeafRefused` whose message starts with its class.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Optional, Union

from . import engine, epoch, phase_leaf, pp_leaf_overlay
from .canon import epoch_of

EPOCH = pp_leaf_overlay.EPOCH
RULE = "ptp-phase-leaf-v1"
PTP_SCHEMA_PREFIX = "forshor.ptp-"
#: The kinds of leaf a PhaseTripleProduct policy takes (Lean's `ptpLeafForm`).
FORMS = ("rotations",)


#: The Table 13 row "a PhaseTripleProduct policy with a leaf, `.catalyticB2` or a sliced adder: Q" (approved by the owner, 2026-12-08,
#: with the words of `AGENT_RULES.md`). With the switch on a PhaseTripleProduct leaf or primitive panel carries `qubit_words`: the row's Q is the
#: board's Q plus the option's extra qubits, a priced count. Switched off, the panel keeps the engine's own Q label and rule.
N2_APPROVED = True
N2_QUBITS_LABEL = "Q: the PhaseTripleProduct board's Q plus the option's extra qubits (a priced count, not proved in Lean)"
N2_QUBITS_RULE_SENTENCE = ("This row's Q is the PhaseTripleProduct board's Q plus the extra qubits of the declared option, a "
                           "priced count; Lean attests the declaration and the policy's tables, not the option's qubits or T.")


def qubit_words(view: Dict[str, Any]) -> Optional[tuple]:
    """`(label, rule)` for the panel of a PhaseTripleProduct option row under the approved wording, or None when the switch is
    off (the panel keeps the engine's words)."""
    if not N2_APPROVED:
        return None
    return N2_QUBITS_LABEL, f"{view['qubits_rule']} {N2_QUBITS_RULE_SENTENCE}"


def rule_fingerprint() -> str:
    """This file, then the two modules it prices through, so a change to any of them is a new rule."""
    h = sha256(Path(__file__).read_bytes())
    for name in ("pp_leaf_overlay.py", "phase_leaf.py"):
        h.update(f"\0{name}\0".encode())
        h.update((Path(__file__).parent / name).read_bytes())
    return h.hexdigest()


def is_ptp_document(document: Any) -> bool:
    """Whether `document` is a compiled PhaseTripleProduct submission (its schema is `forshor.ptp-*`)."""
    return isinstance(document, dict) and str(document.get("schema", "")).startswith(PTP_SCHEMA_PREFIX)


def parse_leaf(document: Any) -> Optional[phase_leaf.Leaf]:
    """The leaf a compiled PhaseTripleProduct document declares, or None (no leaf, which includes the explicit default:
    it prints nothing). Refuses by name: a document that is not PhaseTripleProduct, a leaf beside `submitted_primitive`
    (`R:leaf-twice`, Lean's `ptpLeafTwice`), a form other than `rotations` (`R:leaf-ptp`), and a malformed leaf by
    `phase_leaf.leaf_of_selection`'s classes."""
    if not isinstance(document, dict) or phase_leaf.LEAF_KEY not in document:
        return None
    phase_leaf.need(is_ptp_document(document), "R:leaf-malformed",
                    "the PhaseTripleProduct leaf reader was given a document that is not a forshor.ptp-* submission")
    phase_leaf.need(phase_leaf.PRIMITIVE_KEY not in document, "R:leaf-twice",
                    f"the document carries both {phase_leaf.PRIMITIVE_KEY} and {phase_leaf.LEAF_KEY}: each chooses the leaf "
                    "of the run; declare one of them")
    leaf = phase_leaf.leaf_of_selection(document[phase_leaf.LEAF_KEY])
    phase_leaf.need(leaf.form in FORMS, "R:leaf-ptp",
                    f"a {leaf.form} leaf is a PhaseProduct construction: a PhaseTripleProduct policy takes `.rotations m` only")
    return leaf


def leaf_of(document: Any) -> Optional[Dict[str, Any]]:
    """The compiled `LEAF_KEY` object of a PhaseTripleProduct document, or None (`parse_leaf`'s refusals)."""
    leaf = parse_leaf(document)
    return None if leaf is None else dict(leaf.selection())


def qualification(document: Any) -> Optional[Dict[str, Any]]:
    """The receipt's `localPhaseLeafQualification` for a PhaseTripleProduct document's leaf, or None: the compiled
    selection and the rule that prices it on the `ptp` board. Re-derived at publication and compared."""
    leaf = parse_leaf(document)
    if leaf is None:
        return None
    return {"leaf": leaf.selection(), "form": leaf.form, "board": "ptp", "paramsSha256": leaf.params_sha256(),
            "pricingRule": RULE, "ruleSha256": rule_fingerprint(), "publishable": True}


def _check_view(view: Dict[str, Any], delta) -> None:
    eng = engine.load()
    phase_leaf.need(epoch_of(epoch.model_of()) == EPOCH, "R:leaf-route",
                    f"the PhaseTripleProduct leaf rule is qualified against engine model {EPOCH} only")
    phase_leaf.need(view.get("mode") == eng.tables.TRIPLE, "R:leaf-route",
                    f"a PhaseTripleProduct leaf is priced on the PhaseTripleProduct board only, not a {view.get('mode')!r} view")
    phase_leaf.need(view.get("n") == eng.fullalg.HERO_N and view.get("widths") == "exact", "R:leaf-route",
                    "the PhaseTripleProduct leaf is priced on the exact-width benchmark only")
    phase_leaf.need(float(view.get("delta")) == float(pp_leaf_overlay.delta_of(delta)), "R:leaf-route",
                    f"the view was priced at delta {view.get('delta')!r}, not {delta!r}")


def project(policy, view: Dict[str, Any], leaf: Union[phase_leaf.Leaf, Dict[str, Any]], delta) -> Dict[str, Any]:
    """The leaf's price on the PhaseTripleProduct board against the frozen default `view` of the same policy (a triple
    policy at exact widths). The default price in `view` is not touched. The block has `pp_leaf_overlay`'s shape (the results
    contract's `leafPriceSchema`) with this module's rule; `qubits` is present only for a channel (the board's Q + 1)."""
    leaf = leaf if isinstance(leaf, phase_leaf.Leaf) else phase_leaf.leaf_of_selection(leaf)
    phase_leaf.need(leaf.form in FORMS, "R:leaf-ptp",
                    f"a {leaf.form} leaf is a PhaseProduct construction: a PhaseTripleProduct policy takes `.rotations m` only")
    _check_view(view, delta)
    block = pp_leaf_overlay._rotations(view, leaf, delta)
    block["rule"] = RULE
    block["params"]["ruleSha256"] = f"sha256:{rule_fingerprint()}"
    block["params"]["qubitConvention"] = "board_q_plus_extra"   # a short label: the contract holds params to scalars and labels
    return block
