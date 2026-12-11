"""The source gate's selective kick (`step2 := some .selectiveKick`, `step4 := some (.selectiveKick { maxGradientBits := b })`): the
shipped spellings are admitted on Step 2 and Step 4 beside the semiclassical readout and parsed to `{step: bits}`; a step other than
those, a bit count outside 4 to 32, the coherent readout, the HRS-PP-hybrid, a full-board primitive, a PhaseProduct leaf, an
approximate-QFT driver, a catalytic step and a synthesis method beside it are refused by name; a design with no kick parses as it did.
Each test names the production change that would fail it."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.ci import policy_source as ps  # noqa: E402
from scripts.ci.test_policy_source import FULL_IMPORT, MEASURED, source  # noqa: E402
from scripts.ci.test_policy_source_leaf import AQFT_IMPORT, B2, CMP_IMPORT, DRIVER, HYBRID  # noqa: E402

CLS = ps.KICK_CLASS
CEILING = "⟨25, 5, by decide, by decide, by decide⟩"
LEAF = "def submittedPhaseLeaf : Shor.PhaseLeaf := .rotations .fallback"
LEAF_IMPORT = "import ForShor.ShorVerification.Framework.PhaseLeaf\n"


def design(body, *extra, measured=MEASURED, imports=FULL_IMPORT, namespace="PolicySubmission"):
    return source(*([measured] if measured else []), *extra, f"def submittedFullRunDesign : Shor.FullRunDesign :=\n  {{ {body} }}",
                  imports=imports, namespace=namespace)


class Admitted(unittest.TestCase):
    def test_the_shipped_spellings_are_admitted_and_parsed(self):
        # Fails if a spelling of the kick (bare, empty record, bits, bits and the one shell, qualified, parenthesised) is refused, or is
        # read as another bit count: the bare form is the widest gradient (32 bits).
        for value, bits in ((".selectiveKick", 32), ("(.selectiveKick)", 32), ("(.selectiveKick {})", 32),
                            ("(.selectiveKick { maxGradientBits := 8 })", 8), ("(.selectiveKick { maxGradientBits := 4 })", 4),
                            ("(Shor.PhaseBackend.selectiveKick { maxGradientBits := 32 })", 32),
                            ("(.selectiveKick { maxGradientBits := 12, shell := .signedProduct })", 12),
                            ("(.selectiveKick { shell := Shor.KickShell.signedProduct })", 32)):
            with self.subTest(value=value):
                text = design(f"step4 := some {value}")
                self.assertEqual(ps.declared_kicks(f"step4 := some {value}"), {"step4": bits})
                ps.validate(text)
                self.assertIs(ps.declared_full_run(text), True)

    def test_step2_and_step4_together_and_beside_the_explicit_default(self):
        # Fails if one step's kick hides the other's, or the explicit-default neighbour `step2 := some .rossSelinger` is read as a kick.
        self.assertEqual(ps.declared_kicks("step2 := some (.selectiveKick { maxGradientBits := 6 }), step4 := some .selectiveKick"),
                         {"step2": 6, "step4": 32})
        self.assertEqual(ps.declared_kicks("step2 := some .rossSelinger, step4 := some .fallback"), {})
        ps.validate(design("step2 := some (.selectiveKick { maxGradientBits := 6 }), step4 := some .selectiveKick"))
        ps.validate(design("step2 := some .rossSelinger, step4 := some .selectiveKick"))

    def test_a_design_without_a_kick_parses_as_it_did(self):
        # Fails if the kick reading touches a design that names no kick (data family, catalytic step, method).
        for body in ("data := some ⟨.rossSelinger, .exact⟩", f"step2 := some (.catalytic {CEILING})", "synthesis := some .direct"):
            with self.subTest(body=body):
                self.assertEqual(ps.declared_kicks(body), {})

    def test_the_kick_is_priced_beside_no_qft_family(self):
        # Fails if a QFT family (even the default Ross-Selinger exact one: the compiled design carries it) is admitted beside a kick, which the
        # intake refuses at verification.
        for body in ("data := some ⟨.rossSelinger, .exact⟩, step4 := some .selectiveKick", "work := some ⟨.catalytic, .exact⟩, step2 := some .selectiveKick"):
            with self.subTest(body=body):
                with self.assertRaises(ValueError) as caught:
                    ps.validate(design(body))
                self.assertIn(f"{CLS}-design", str(caught.exception))


class Refused(unittest.TestCase):
    def refused(self, text, cls):
        with self.assertRaises(ValueError) as caught:
            ps.validate(text)
        message = str(caught.exception)
        self.assertTrue(message.startswith("submittedFullRunDesign is not accepted as written: line "), message)
        self.assertIn(f"{cls}:", message)
        return message

    def test_a_step_that_is_not_step2_or_step4(self):
        # Fails if a kick on Step 1 or Step 5 (a controlled or a shared product: not the uncontrolled fixed-coefficient products) is admitted.
        for step in ("step1", "step5"):
            with self.subTest(step=step):
                self.assertIn(f"`{step} := some .selectiveKick`", self.refused(design(f"{step} := some .selectiveKick"), f"{CLS}-step"))

    def test_a_bit_count_outside_the_offered_range(self):
        # Fails if the offered range (4 to 32) moves: 3 and 33 are refused, 4 and 32 are admitted (above).
        for bits in (0, 1, 3, 33, 64):
            with self.subTest(bits=bits):
                self.refused(design(f"step4 := some (.selectiveKick {{ maxGradientBits := {bits} }})"), f"{CLS}-bits")

    def test_the_coherent_readout_and_no_readout(self):
        # Fails if a kick is admitted where no semiclassical readout is declared (the coherent run prices no kick).
        self.refused(design("step4 := some .selectiveKick", measured=None), f"{CLS}-route")
        self.refused(design("step4 := some .selectiveKick", measured="def submittedDesign : Shor.SubmissionDesign := { readout := .coherent }"),
                     f"{CLS}-route")

    def test_what_a_kick_is_not_priced_beside(self):
        # Fails if a kick is admitted beside the hybrid comparator, a full-board primitive, a PhaseProduct leaf or an approximate-QFT driver.
        hybrid = design("step4 := some .selectiveKick", HYBRID, imports=FULL_IMPORT + CMP_IMPORT)
        self.refused(hybrid, f"{CLS}-design")
        primitive = design("step4 := some .selectiveKick", B2, imports=FULL_IMPORT + "import ForShor.ShorVerification.Framework.PrimitiveSynthesis\n")
        self.refused(primitive, f"{CLS}-design")
        aqft = design("step4 := some .selectiveKick", DRIVER, imports=FULL_IMPORT + AQFT_IMPORT)
        self.refused(aqft, f"{CLS}-design")

    def test_a_leaf_beside_a_kick_is_refused_by_the_leafs_own_rule(self):
        # Fails if the leaf gate stops naming the kick it is not priced beside (`R:leaf-design`).
        with self.assertRaises(ValueError) as caught:
            ps.validate(design("step4 := some .selectiveKick", LEAF, imports=FULL_IMPORT + LEAF_IMPORT))
        self.assertIn("R:leaf-design", str(caught.exception))

    def test_a_catalytic_step_or_a_method_beside_a_kick(self):
        # Fails if a catalytic phase step or a synthesis method (global, a family's or a step's) is priced beside a kick.
        self.refused(design(f"step2 := some (.catalytic {CEILING}), step4 := some .selectiveKick"), f"{CLS}-design")
        for body in ("synthesis := some .fallback, step4 := some .selectiveKick", "dataRotations := some .fallback, step4 := some .selectiveKick",
                     "step2 := some .direct, step4 := some .selectiveKick"):
            with self.subTest(body=body):
                self.refused(design(body), f"{CLS}-method")

    def test_a_topology_beside_a_kick(self):
        # Fails if a multiplier topology is admitted beside a kick (the reference topology only).
        with self.assertRaises(ValueError):
            ps.validate(design("multiplier := .quotientStream, step4 := some .selectiveKick"))

    def test_the_phasetripleproduct_board(self):
        # Fails if a kick is admitted on the PhaseTripleProduct board (it has no order-finding run).
        with self.assertRaises(ValueError):
            ps.validate(design("step4 := some .selectiveKick", namespace="PTPPolicySubmission"))

    def test_a_declared_name_is_one_declaration(self):
        # Fails if a second full-run declaration (a copy of the design) is admitted beside a kick.
        twice = design("step4 := some .selectiveKick") .replace("def points", "def submittedFullRunDesign : Shor.FullRunDesign := .reference\ndef points")
        with self.assertRaises(ValueError):
            ps.validate(twice)


class Identity(unittest.TestCase):
    def test_no_refusal_text_of_a_non_kick_design_moved(self):
        # Fails if a design that names no kick is refused with another message than the base gate's (the full-run refusal anchor, its cause).
        with self.assertRaises(ValueError) as caught:
            ps.validate(design("multiplier := .splitCompare"))
        self.assertIn("multiplier topology", str(caught.exception))
        self.assertNotIn(CLS, str(caught.exception))


if __name__ == "__main__":
    unittest.main()
