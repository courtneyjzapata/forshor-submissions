"""The PhaseTripleProduct option matrix at the source gate (rows F2 and F3): every combination of the options with each other and
with the declarations the board refuses, with the verdict written down from the rules BEFORE it was run. `accept` is a source
the gate passes (the intake and the pricers decide the rest); a refusal names its `R:` id, or the declaration that is refused.
Each expectation names the production change that would fail it: opening the route to `uniform` or `cma`, dropping the
`R:leaf-twice` check, or letting a driver or a comparator through beside an option."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.ci import policy_source as ps  # noqa: E402

BASE = ("import ForShor.ShorVerification.Framework.ToomCookTable\nimport ForShor.ShorVerification.Framework.Policy\n"
        "import ForShor.ShorVerification.Submission.Decide\n")
IMPORTS = {"submittedPhaseLeaf": "import ForShor.ShorVerification.Framework.PhaseLeaf\n",
           "AqftDriver": "import ForShor.ShorVerification.Framework.AqftDriver\n",
           "ComparatorChoice": "import ForShor.ShorVerification.Framework.ComparatorChoice\n"}
CEILING = "⟨25, 5, by decide, by decide, by decide⟩"


def leaf(value):
    return f"def submittedPhaseLeaf : Shor.PhaseLeaf := {value}"


B2 = "def submittedPrimitive : Shor.PrimitiveSynthesis := .catalyticB2"
B3 = "def submittedPrimitive : Shor.PrimitiveSynthesis := .adaptiveB3"
DRIVER = "def submittedAqftDriver : Shor.AqftDriver := { work := .directCT 85 }"
HYBRID = "def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid"
SEMICLASSICAL = "def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }"
FALLBACK, DIRECT = leaf(".rotations .fallback"), leaf(".rotations .direct")


def source(*lines, board="PTPPolicySubmission"):
    text = "".join(lines)
    head = BASE + "".join(imp for key, imp in IMPORTS.items() if key in text)
    return f"{head}namespace {board}\n" + "".join(f"{line}\n" for line in lines) + f"def points := #[1, 2, 3]\nend {board}\n"


#: name -> (source, expected verdict). A verdict is "accept", an `R:` id, or a fragment of the refusal's own words.
MATRIX = {
    "none": (source(), "accept"),
    "leaf-fallback": (source(FALLBACK), "accept"),
    "leaf-mixed-fallback": (source(leaf(".rotations .mixedFallback")), "accept"),
    "leaf-direct": (source(DIRECT), "accept"),
    "leaf-explicit-default": (source(leaf(".rotations .rossSelinger")), "accept"),
    "leaf-uniform": (source(leaf(".uniform")), "R:leaf-ptp"),
    "leaf-cma": (source(leaf(f".cma {CEILING}")), "R:leaf-ptp"),
    "leaf-cma-mixed": (source(leaf(f".cma {CEILING} (some 24) .mixedFallback")), "R:leaf-ptp"),
    "b2": (source(B2), "accept"),
    "b3": (source(B3), "accept"),                       # the intake route refuses it (`ptp_route.admits`), not the source gate
    "b2-beside-the-explicit-default-leaf": (source(B2, leaf(".rotations .rossSelinger")), "accept"),
    "b2-beside-a-leaf": (source(B2, FALLBACK), "R:leaf-twice"),
    "b3-beside-a-leaf": (source(B3, FALLBACK), "R:leaf-twice"),
    "two-leaves": (source(FALLBACK, DIRECT), "submittedPhaseLeaf"),
    "leaf-beside-a-driver": (source(FALLBACK, DRIVER), "submittedAqftDriver"),
    "leaf-beside-a-comparator": (source(FALLBACK, HYBRID), "submittedComparator"),
    "b2-beside-a-driver": (source(B2, DRIVER), "submittedAqftDriver"),
    "b2-beside-a-comparator": (source(B2, HYBRID), "submittedComparator"),
    "leaf-beside-a-readout-design": (source(FALLBACK, SEMICLASSICAL), "accept"),   # the intake route refuses the readout
    "tree-board-leaf": (source(FALLBACK, board="TreePolicySubmission"), "not a tree submission"),
    "phase-product-uniform-leaf": (source(leaf(".uniform"), board="PolicySubmission"), "accept"),
    "phase-product-b2": (source(B2, board="PolicySubmission"), "accept"),
}


def verdict(text):
    try:
        ps.validate(text)
    except ValueError as error:
        return str(error)
    return "accept"


class Matrix(unittest.TestCase):
    def test_every_combination_has_its_predicted_verdict(self):
        for name, (text, want) in MATRIX.items():
            got = verdict(text)
            if want == "accept":
                self.assertEqual(got, "accept", name)
            else:
                self.assertIn(want, got, name)
                self.assertNotEqual(got, "accept", name)

    def test_a_refused_pair_is_refused_by_the_id_of_its_cause(self):
        # A refusal that names the wrong class would send the participant to the wrong repair.
        self.assertNotIn("R:leaf-twice", verdict(MATRIX["leaf-uniform"][0]))
        self.assertNotIn("R:leaf-ptp", verdict(MATRIX["b2-beside-a-leaf"][0]))

    def test_the_matrix_covers_every_option_pair_it_names(self):
        self.assertGreaterEqual(len(MATRIX), 22)
        self.assertEqual({w for _, w in MATRIX.values()} >= {"accept", "R:leaf-ptp", "R:leaf-twice"}, True)


if __name__ == "__main__":
    unittest.main()
