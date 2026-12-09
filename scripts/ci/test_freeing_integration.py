"""Cross-lead behaviour of the integrated gate (WS-int, stage S3-py): the pairs and triples that no single lead's branch decides alone.

Gate side only (standard library plus the repository's gate); the priced side of the same pairs is in
`evaluation/export_v2/pytests/test_freeing_integration.py`. Each test names the production change that would fail it.
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE))
from scripts.ci import policy_source as ps  # noqa: E402

IMPORTS = {"base": "import ForShor.ShorVerification.Framework.ToomCookTable\nimport ForShor.ShorVerification.Framework.Policy\n"
                   "import ForShor.ShorVerification.Submission.Decide\n",
           "hyb": "import ForShor.ShorVerification.Framework.ComparatorChoice\n",
           "b2": "import ForShor.ShorVerification.Framework.PrimitiveSynthesis\n",
           "leaf": "import ForShor.ShorVerification.Framework.PhaseLeaf\n",
           "drv": "import ForShor.ShorVerification.Framework.AqftDriver\n",
           "fr": "import ForShor.ShorVerification.Framework.FullRunDesign\n"}
CAT = "(.catalytic ⟨1, 3, by decide, by decide, by decide⟩)"
MEAS = "def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }\n"
LINES = {"hyb": "def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n",
         "b2": "def submittedPrimitive : Shor.PrimitiveSynthesis := .catalyticB2\n",
         "drv": "def submittedAqftDriver : Shor.AqftDriver := { work := .directCT 85 }\n",
         "cma": "def submittedPhaseLeaf : Shor.PhaseLeaf := .cma ⟨25, 5, by decide, by decide, by decide⟩\n",
         "rot": "def submittedPhaseLeaf : Shor.PhaseLeaf := .rotations .fallback\n",
         "sliced": "def slicedAdd : Bool := true\n"}


def source(parts=(), fields="", measured=True, board="PolicySubmission"):
    imports = IMPORTS["base"] + "".join(IMPORTS[p] for p in ("hyb", "b2", "drv") if p in parts) \
        + (IMPORTS["leaf"] if {"cma", "rot"} & set(parts) else "") + (IMPORTS["fr"] if fields else "")
    body = (MEAS if measured else "") + "".join(LINES[p] for p in ("hyb", "drv", "b2", "cma", "rot") if p in parts)
    if fields:
        body += "def submittedFullRunDesign : Shor.FullRunDesign :=\n  { " + fields + " }\n"
    body += "def points := #[1, 2, 3]\n" + (LINES["sliced"] if "sliced" in parts else "")
    return f"{imports}namespace {board}\n{body}end {board}\n"


def admitted(*args, **kwargs):
    try:
        ps.validate(source(*args, **kwargs))
    except ValueError as error:
        return False, str(error)
    return True, ""


class CoherentHybridFollowsLean(unittest.TestCase):
    """Item (c): beside the coherent readout the HRS-PP-hybrid takes Lean's `coherentOffered` designs only. Fails if the gate
    admits QFT families or catalytic steps alone there (co's G1 literal without the `_coherent_offered` condition)."""

    def test_families_alone_are_refused(self):
        ok, why = admitted(("hyb",), "data := some ⟨.rossSelinger, .exact⟩, work := some ⟨.rossSelinger, .exact⟩", measured=False)
        self.assertFalse(ok, why)

    def test_catalytic_step_alone_is_refused(self):
        self.assertFalse(admitted(("hyb",), f"step2 := some {CAT}", measured=False)[0])

    def test_exponent_family_with_families_is_admitted(self):
        self.assertTrue(admitted(("hyb",), "exponent := some ⟨.catalytic, .exact⟩, data := some ⟨.rossSelinger, .exact⟩", measured=False)[0])

    def test_a_synthesis_method_is_admitted(self):
        self.assertTrue(admitted(("hyb",), "synthesis := some .fallback", measured=False)[0])

    def test_step_four_method_is_admitted_beside_the_coherent_hybrid(self):
        """Cross-lead item (b): h's A2/H5 beside co's G1/G2 on the coherent hybrid (the source gate's field list takes `step4`)."""
        self.assertTrue(admitted(("hyb",), "step4 := some .fallback", measured=False)[0])

    def test_a_catalytic_step_beside_a_method_is_refused(self):
        self.assertFalse(admitted(("hyb",), f"synthesis := some .fallback, step2 := some {CAT}", measured=False)[0])


class MeasuredCrossRows(unittest.TestCase):
    def test_hybrid_step_one_and_a_step_four_method(self):
        """A1 (st) with A2 (h): a catalytic Step 1 and a Step 4 method beside the measured hybrid."""
        self.assertTrue(admitted(("hyb",), f"step1 := some {CAT}, step4 := some .fallback")[0])

    def test_hybrid_catalytic_step_four_stays_refused(self):
        self.assertFalse(admitted(("hyb",), f"step4 := some {CAT}")[0])

    def test_driver_with_a_catalytic_step_and_a_method(self):
        """C2 (st) x C4 (x): the triple on the reference driver."""
        self.assertTrue(admitted(("drv",), f"step2 := some {CAT}, synthesis := some .fallback")[0])

    def test_driver_with_catalytic_b2_and_with_the_hybrid(self):
        self.assertTrue(admitted(("drv", "b2"))[0])
        self.assertTrue(admitted(("hyb", "drv", "b2"))[0])

    def test_the_cma_leaf_stays_refused_beside_the_reference_driver(self):
        """C5 is BLOCKED for the cma leaf: fails if a hunk admits the pair without a priced route."""
        self.assertFalse(admitted(("drv", "cma"))[0])

    def test_scratch_family_is_not_decided_by_the_gate_beside_the_hybrid(self):
        """Base behaviour kept: beside the measured hybrid a `scratch` family is Lean's refusal, not the gate's."""
        self.assertEqual(admitted(("hyb",), "scratch := some ⟨.catalytic, .exact⟩")[0],
                         admitted(("hyb",), "data := some ⟨.catalytic, .exact⟩")[0])


class Slicedcross(unittest.TestCase):
    def test_sliced_beside_each_freed_pair(self):
        for parts in (("hyb", "sliced"), ("drv", "sliced"), ("b2", "sliced"), ("drv", "b2", "sliced")):
            with self.subTest(parts=parts):
                self.assertTrue(admitted(parts)[0], parts)

    def test_ptp_with_catalytic_b2_and_sliced(self):
        """F3 (pt) with D4 (sl): a PhaseTripleProduct file with `.catalyticB2` and `slicedAdd`."""
        self.assertTrue(admitted(("b2", "sliced"), board="PTPPolicySubmission")[0])

    def test_ptp_keeps_the_hybrid_and_the_driver_refusals(self):
        self.assertFalse(admitted(("hyb",), board="PTPPolicySubmission")[0])
        self.assertFalse(admitted(("drv",), board="PTPPolicySubmission")[0])


class OwnerGatedFlags(unittest.TestCase):
    """The owner's switches, as ruled on 2026-12-08: N2_APPROVED is on (the PhaseTripleProduct option row of Table 13 is approved);
    SLICED_TREE_Q_PROVED and synthesis_note.ENABLED are off (no proof record for a sliced tree's Q; the synthesis note is not released).
    Fails if a merge flips one."""

    def test_flags(self):
        sys.path[:0] = [str(HERE.parents[1] / "evaluation")]
        from export_v2 import ptp_leaf_overlay, sliced_v2, synthesis_note
        self.assertIs(ptp_leaf_overlay.N2_APPROVED, True)
        self.assertIs(sliced_v2.SLICED_TREE_Q_PROVED, False)
        self.assertIs(synthesis_note.ENABLED, False)


if __name__ == "__main__":
    unittest.main()
