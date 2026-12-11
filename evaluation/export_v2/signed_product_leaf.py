"""The signed-product leaf (`submittedPhaseLeaf := .signedProduct`): the PhaseProduct leaf's product arithmetic built row by
row with the sign folded into the rows (`SignedProduct`, the engine's in-epoch bloq), in place of the board leaf's unsigned
`Product` plus four controlled sign-fold adders. One opt-in leaf FORM beside `rotations`, `uniform` and `cma`; a NEW module, so
no frozen byte (`phase_leaf.py`, the overlays) moves and no published price or `ruleSha256` changes.

THE NAME. The working name is held in ONE constant per layer, so a rename is a mechanical edit:

  here (Python pricing layer)   NAME (the Lean constructor), FORM (the compiled form label), LABEL (the public label),
                                CLASS (the refusal-class stem)
  scripts/ci/policy_source.py   SHELL_LEAF_CTOR, SHELL_LEAF_FORM, SHELL_LEAF_CLASS (the source gate)
  Lean (ForShor)                `PhaseLeaf.signedProduct` (Framework/PhaseLeaf.lean; one constructor name)
  site                          `signed_product` in the leaf schemas, `LEAF_SHELL_LABEL`

THE DECLARATION. `.signedProduct` takes no argument: the leaf's rotations are the board's (the same count, the same per-rotation
tolerance, the same pool and ledger), and the rotation synthesis stays whatever the rest of the policy declares. It prints

    {"schema": "forshor.phase-leaf/v1", "form": "signed_product"}

under `phase_leaf.LEAF_KEY`. Anything else under that form (a method, a ceiling, extra keys) is refused by name.

THE ARITHMETIC (engine `catalysis/leaf.py`, `cost_conventions.ProductPhaseLeaf`; read, never edited). For one lx x lz leaf:

  board leaf     Product(lx, lz), Product^-1, and four controlled sign-fold adders (CAdd + CAdd^-1 at each operand width)
  shell          SignedProduct(lx, lz) and its uncompute: lx rows, row i = And(x_i, z) + Add(QUInt(lz + 1))
  T              w x w: board 16 w^2 + 24 w - 16, shell 16 w^2, so the shell saves 24 w - 16 T; in general the engine's own
                 `split` (`phase_overlay._leaf_costs`); the rotations (lx + lz per leaf) are identical
  qubits         Qualtran QubitCount: shell 2 (lx + lz) + 2 lz + 1, board leaf 4 max(lx, lz). A w x w leaf: 6 w + 1 against
                 4 w, a difference of 2 w + 1: the owner's charge (`shell_qubit_charge` generalises it to lx x lz).

THE Q CHARGE (decision D2). The board's Q formula gives its own leaf no qubits, so the shell is charged only what it holds above
the board leaf (`shell_qubit_charge`: 2 w + 1 on a w x w leaf), live while that leaf runs. Leaves run one
at a time inside a phase, so a phase's charge is the largest of its leaves' (`phase_charge`), added to that phase's live qubits
on the run's own timeline (`qft_overlay.site_excess(leaf=)`); the run's Q rises only if a charged phase becomes the peak.
`shell_qubit_charge` is the one place the rule lives (Lean: `Shor.PhaseLeaf.signedProductExtraQubits`).

Fail closed: every refusal is a `phase_leaf.LeafRefused` (a `ValueError`) whose message starts with its class.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Iterable, Optional

from . import phase_leaf
from .phase_leaf import LeafRefused, Leaf, refuse, need

#: THE NAME (one constant per layer; see the module docstring for the other layers).
NAME = "signedProduct"
FORM = "signed_product"
LABEL = "signed-product leaf"
CLASS = "R:" + "signed-product"      # the stem of the refusal ids of this leaf

#: Every refusal class this module and its pricer raise.
REFUSAL_CLASSES = ("R:signed-product-malformed", "R:signed-product-ptp", "R:signed-product-twice", "R:signed-product-aqft",
                   "R:signed-product-design", "R:signed-product-route", "R:signed-product-census", "R:signed-product-qubits")


def rule_fingerprint() -> str:
    """The sha256 of this module's bytes (the pricer, `signed_product_overlay`, hashes it with its own)."""
    return sha256(Path(__file__).read_bytes()).hexdigest()


# ============================================================================ the declaration
@dataclass(frozen=True)
class SignedProductLeaf(Leaf):
    """The one declaration `.signedProduct`: no method, no ceiling. It is a `phase_leaf.Leaf` (so every binder that reads a
    leaf by `.form`, `.printed`, `.selection()`, `.label()`, `.declared()` and `.params_sha256()` reads it)."""

    form: str = FORM

    @property
    def printed(self) -> bool:
        return True

    def selection(self) -> Optional[Dict[str, Any]]:
        return {"schema": phase_leaf.SCHEMA, "form": FORM}

    def canonical(self) -> "SignedProductLeaf":
        return self

    def label(self) -> Optional[Dict[str, Any]]:
        return {"form": FORM}

    def declared(self) -> Dict[str, Any]:
        return {}

    def declared_kind(self) -> str:
        """The declaration's own kind of T: the shell is exact arithmetic, so deterministic; a run whose base price is an
        expectation (a synthesis method on its rotations) stays expected, as every leaf block beside one does."""
        return "deterministic"

    @property
    def allowance(self) -> Fraction:
        refuse(f"{CLASS}-malformed", "a signed-product leaf has no error ceiling")


def is_form(value: Any) -> bool:
    """Whether `value` (a compiled leaf object, a `Leaf`, or a declaration dict) names this leaf form."""
    if isinstance(value, Leaf):
        return value.form == FORM
    return isinstance(value, dict) and value.get("form") == FORM


def leaf_of_selection(value: Any) -> Leaf:
    """`phase_leaf.leaf_of_selection` with this form added: the compiled object is exactly `{schema, form}`. Every other
    value is `phase_leaf`'s to read or refuse."""
    if isinstance(value, SignedProductLeaf):
        return value
    if not is_form(value):
        return phase_leaf.leaf_of_selection(value)
    need(set(value) == {"schema", "form"}, f"{CLASS}-malformed",
         f"a {LABEL} carries exactly schema and form, not {sorted(value)}: it takes no method and no ceiling")
    need(value.get("schema") == phase_leaf.SCHEMA, f"{CLASS}-malformed",
         f"the compiled leaf names the schema {value.get('schema')!r}, not {phase_leaf.SCHEMA!r}")
    return SignedProductLeaf()


def parse_leaf(document: Any) -> Optional[Leaf]:
    """`phase_leaf.parse_leaf` with this form added. A document naming this form is refused on a PhaseTripleProduct document
    (`-ptp`) and beside the legacy `submitted_primitive` selector (`-twice`: a run has one leaf)."""
    if isinstance(document, dict) and is_form(document.get(phase_leaf.LEAF_KEY)):
        need(phase_leaf.PRIMITIVE_KEY not in document, f"{CLASS}-twice",
             f"the document carries both {phase_leaf.PRIMITIVE_KEY} and a {LABEL}: a run has one leaf; declare one of them")
        need(not str(document.get("schema", "")).startswith("forshor.ptp-"), f"{CLASS}-ptp",
             f"a {LABEL} on a PhaseTripleProduct document: the leaf is not offered on that board")
        return leaf_of_selection(document[phase_leaf.LEAF_KEY])
    return phase_leaf.parse_leaf(document)


def printed_leaf(document: Any) -> Optional[Leaf]:
    leaf = parse_leaf(document)
    return leaf if leaf is not None and leaf.printed else None


# ============================================================================ the arithmetic
def board_leaf_t_square(w: int) -> int:
    """T of the board's w x w leaf product arithmetic (Product, Product^-1, four sign-fold adders): 16 w^2 + 24 w - 16."""
    return 16 * w * w + 24 * w - 16


def shell_leaf_t_square(w: int) -> int:
    """T of the shell's w x w arithmetic, compute and uncompute: 4 w^2 Ands each way, 16 w^2."""
    return 16 * w * w


def shell_saving_square(w: int) -> int:
    """T the shell saves over the board leaf on one w x w leaf: 24 w - 16 (the four sign-fold adders' 4 x 4 x (2w - 1) =
    32 w - 16, less the shell's 8 w for folding the sign into its rows)."""
    return board_leaf_t_square(w) - shell_leaf_t_square(w)


def shell_qubits_total(lx: int, lz: int) -> int:
    """The Qualtran QubitCount of `SignedProduct(lx, lz)`: its operands (lx + lz), its product register (lx + lz) and its
    workspace, 2 lz + 1 (lx rows run one at a time, each holding its lz And targets, one sign-extension qubit and the lz carries
    of `Add(QUInt(lz + 1))`). Checked against the engine bloq in the tests."""
    need(lx >= 1 and lz >= 1, f"{CLASS}-malformed", f"a leaf has positive widths, not {lx} x {lz}")
    return 2 * (lx + lz) + 2 * lz + 1


def board_leaf_qubits(lx: int, lz: int) -> int:
    """The Qualtran QubitCount of the board's leaf (`ProductPhaseLeaf(lx, lz)`): 4 max(lx, lz). Checked against the engine bloq."""
    need(lx >= 1 and lz >= 1, f"{CLASS}-malformed", f"a leaf has positive widths, not {lx} x {lz}")
    return 4 * max(lx, lz)


def shell_qubit_charge(lx: int, lz: int) -> int:
    """The qubits charged to the run's Q for one lx x lz shell leaf (decision D2): what the shell holds live above the board leaf
    it replaces, `max(0, shell_qubits_total - board_leaf_qubits)`. At lx = lz = w this is the owner's 2 w + 1; for lz >= lx it is
    2 lx + 1, for lx > lz it is 4 lz - 2 lx + 1 (0 when negative). The board's own Q gives its leaf no qubits, so only the
    difference is charged, never the leaf's operands or product register."""
    return max(0, shell_qubits_total(lx, lz) - board_leaf_qubits(lx, lz))


def phase_charge(shapes: Iterable) -> int:
    """The charge of one phase whose leaves are the shapes `(lx, lz)`: leaves run one at a time, so the largest."""
    charges = [shell_qubit_charge(lx, lz) for lx, lz in shapes]
    return max(charges) if charges else 0


def leaf_costs(lx: int, lz: int, controlled: bool = False):
    """`(shell T, board T)` of one lx x lz leaf, from the engine's own `split` (`phase_overlay._leaf_costs`), the one source
    of both numbers; the closed forms above agree on w x w (tests)."""
    from . import phase_overlay as po
    return po._leaf_costs(lx, lz, controlled, lambda c, why: need(c, f"{CLASS}-census", why))
