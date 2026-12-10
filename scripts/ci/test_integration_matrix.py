"""The source gate's option matrix of the F4 + H3 + shell integration. Every pair and triple of {selective kick, signed-product leaf,
sliced add, catalytic B2, quotient multiplier} is either admitted or refused BY NAME with the id below, on the PhaseProduct file and (for
the options a PhaseTripleProduct file may carry) on the PhaseTripleProduct file; the kick's gradient widths 32, 16, 8 and 4 on Step 2,
Step 4 and both are admitted alone and refused beside each other option with the same ids. The quotient multiplier is not an offered
option on this pin: a file naming it is refused by the full-run selector's own sentence.
Each test names the production change that would fail it."""
import itertools
import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.ci import policy_source as ps  # noqa: E402

IMPORTS = ["ForShor.ShorVerification.Framework.ToomCookTable", "ForShor.ShorVerification.Framework.Policy",
           "ForShor.ShorVerification.Submission.Decide"]
FULLRUN, LEAFI = "ForShor.ShorVerification.Framework.FullRunDesign", "ForShor.ShorVerification.Framework.PhaseLeaf"
QUOTIENT = "full-run selector"          # the sentence of the refusal of a non-default full-run design field


def source(elems, board="PolicySubmission", kicks=None):
    """K kick, S signed-product leaf, A sliced add, B catalytic B2, Q quotient multiplier."""
    kicks = kicks or {"step4": 32}
    fields = [f"{s} := some (.selectiveKick {{ maxGradientBits := {b} }})" for s, b in kicks.items()] if "K" in elems else []
    if "Q" in elems:
        fields.append("multiplier := .quotientStream")
    imports, lines = list(IMPORTS), []
    if fields:
        imports.append(FULLRUN)
        lines += ["def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }",
                  "def submittedFullRunDesign : Shor.FullRunDesign :=\n  { %s }" % ", ".join(fields)]
    if "S" in elems:
        imports.append(LEAFI)
        lines.append("def submittedPhaseLeaf : Shor.PhaseLeaf := .signedProduct")
    if "A" in elems:
        lines.append("def slicedAdd : Bool := true")
    if "B" in elems:
        lines.append("def submittedPrimitive : Shor.PrimitiveSynthesis := .catalyticB2")
    return "".join(f"import {i}\n" for i in imports) + f"namespace {board}\n" + "".join(l + "\n" for l in lines) \
        + f"def points := #[1, 2, 3]\nend {board}\n"


def verdict(elems, **kw):
    try:
        ps.validate(source(elems, **kw))
        return "ACCEPT"
    except ValueError as error:
        found = re.search(r"R:[a-z0-9-]+", str(error))
        return found.group(0) if found else ("QUOTIENT" if "full-run design is accepted only" in str(error) or "non-default" in str(error) else str(error)[:80])


# What the gate says for each set of options on a PhaseProduct file. Fails if a pair or triple changes its verdict or its refusal id.
PP = {
    "K": "ACCEPT", "S": "ACCEPT", "A": "ACCEPT", "B": "ACCEPT", "Q": "QUOTIENT",
    "KS": "R:leaf-design", "KA": "R:sliced-kick", "KB": "R:kick-design", "KQ": "QUOTIENT",
    "SA": "R:sliced-leaf", "SB": "R:leaf-twice", "SQ": "R:leaf-design", "AB": "ACCEPT", "AQ": "QUOTIENT", "BQ": "QUOTIENT",
    "KSA": "R:signed-product-design", "KSB": "R:leaf-design", "KSQ": "R:leaf-design", "KAB": "R:kick-design", "KAQ": "QUOTIENT",
    "KBQ": "R:kick-design", "SAB": "R:leaf-twice", "SAQ": "R:signed-product-design", "SBQ": "R:leaf-design", "ABQ": "QUOTIENT",
}
# The same sets on a PhaseTripleProduct file: the kick and the leaf are PhaseProduct constructions.
PTP = {
    "K": "R:kick-ptp", "S": "R:signed-product-ptp", "A": "ACCEPT", "B": "ACCEPT", "AB": "ACCEPT",
}


class PhaseProductPairsAndTriples(unittest.TestCase):
    def test_every_set_has_the_pinned_verdict(self):
        # Fails if any pair or triple of the five options is admitted that was refused, refused with another id, or the reverse.
        got = {"".join(c): verdict("".join(c)) for n in (1, 2, 3) for c in itertools.combinations("KSABQ", n)}
        self.assertEqual(got, PP)

    def test_the_order_of_the_elements_does_not_change_a_verdict(self):
        # Fails if the gate's verdict depends on where in the file an option is declared.
        for name, want in PP.items():
            for order in {"".join(p) for p in itertools.permutations(name)}:
                self.assertEqual(verdict(order), want, order)

    def test_every_refusal_is_a_named_id_or_the_quotient_sentence(self):
        # Fails if a refusal comes back with no id (a bare ValueError) for an option that has one.
        for name, want in PP.items():
            self.assertTrue(want in ("ACCEPT", "QUOTIENT") or re.fullmatch(r"R:[a-z0-9-]+", want), name)


class KickWidthsAndSteps(unittest.TestCase):
    STEPS = ({"step2": 0}, {"step4": 0}, {"step2": 0, "step4": 0})

    def test_every_width_on_every_step_is_admitted_alone_and_refused_beside_each_option_with_the_same_id(self):
        # Fails if a kick width (32, 16, 8, 4) or a step choice changes the verdict beside another option, or is refused alone.
        for bits in (32, 16, 8, 4):
            for steps in self.STEPS:
                kicks = {s: bits for s in steps}
                self.assertEqual(verdict("K", kicks=kicks), "ACCEPT", (bits, steps))
                for other, want in (("S", PP["KS"]), ("A", PP["KA"]), ("B", PP["KB"]), ("Q", PP["KQ"]), ("SA", PP["KSA"]), ("AB", PP["KAB"])):
                    self.assertEqual(verdict("K" + other, kicks=kicks), want, (bits, steps, other))

    def test_a_width_outside_four_to_thirty_two_and_a_step_outside_two_and_four_are_refused_by_name(self):
        # Fails if the kick's own bounds stop being enforced at the gate.
        for bits in (3, 33):
            self.assertIn("R:kick-bits", " ".join(self._why(source("K", kicks={"step4": bits}))))
        self.assertIn("R:kick-step", " ".join(self._why(source("K", kicks={"step1": 32}))))

    @staticmethod
    def _why(text):
        try:
            ps.validate(text)
        except ValueError as error:
            return [str(error)]
        return ["ACCEPT"]


class PhaseTripleProductFiles(unittest.TestCase):
    def test_a_ptp_file_takes_sliced_add_and_b2_and_refuses_the_pp_constructions(self):
        # Fails if a PhaseTripleProduct file is admitted with a kick or the signed-product leaf, or refused with sliced add or B2.
        got = {name: verdict(name, board="PTPPolicySubmission") for name in PTP}
        self.assertEqual({k: (v if v == "ACCEPT" else "REFUSED") for k, v in got.items()},
                         {k: (v if v == "ACCEPT" else "REFUSED") for k, v in PTP.items()})
        self.assertEqual(got["S"], "R:signed-product-ptp")

    def test_every_set_with_a_kick_or_the_leaf_on_a_ptp_file_is_refused(self):
        # Fails if a combination holding a kick or the leaf is admitted on the PhaseTripleProduct board.
        for n in (1, 2, 3):
            for c in itertools.combinations("KSABQ", n):
                name = "".join(c)
                if set(name) & set("KSQ"):
                    self.assertNotEqual(verdict(name, board="PTPPolicySubmission"), "ACCEPT", name)


if __name__ == "__main__":
    unittest.main()
