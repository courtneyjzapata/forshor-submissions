"""The source gate's signed-product leaf (`def submittedPhaseLeaf : Shor.PhaseLeaf := .signedProduct`): the one shipped spelling
(and its qualified form) is recognised and parsed to `{"form": "signed_product"}`; every other spelling, an argument, a second
declaration, the PhaseTripleProduct board, the leaf beside catalyticB2, an approximate-QFT driver, a multiplier topology, a QFT
family construction or a catalytic step are refused by name; the other leaf forms parse exactly as before. Each test names the
production change that would fail it."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.ci import policy_source as ps  # noqa: E402
from scripts.ci.test_policy_source_leaf import (AQFT_IMPORT, B2, CEILING, CMP_IMPORT, DRIVER, HEAD, HYBRID, leaf,  # noqa: E402
                                                source)

SHELL = {"form": ps.SHELL_LEAF_FORM}
VALUE = f".{ps.SHELL_LEAF_CTOR}"
CLS = ps.SHELL_LEAF_CLASS


class Forms(unittest.TestCase):
    def test_the_shipped_spellings_are_recognised_and_parsed(self):
        # Fails if either spelling is refused or parsed to another declaration (the compiled form is the Python layer's).
        for value in (VALUE, f"Shor.PhaseLeaf.{ps.SHELL_LEAF_CTOR}"):
            text = source(leaf(value))
            self.assertEqual(ps.declared_leaf(text), SHELL, value)
            ps.validate(text)
        tree = source(leaf(VALUE), board="TreePolicySubmission")
        self.assertEqual(ps.declared_leaf(tree), SHELL)

    def test_the_other_forms_parse_as_they_did(self):
        # Fails if the shell alternative changes what an existing form parses to.
        self.assertEqual(ps.declared_leaf(source(leaf(".uniform"))), {"form": "uniform"})
        self.assertEqual(ps.declared_leaf(source(leaf(".rotations .direct"))), {"form": "rotations", "method": "direct"})
        self.assertEqual(ps.declared_leaf(source(leaf(f".cma {CEILING} (some 24) .fallback")))["rest"], "fallback")
        self.assertIsNone(ps.declared_leaf(source(leaf(".rotations .rossSelinger"))))

    def test_the_leaf_framework_import_is_admitted_beside_it_only(self):
        # Fails if the leaf's module becomes an ordinary import, or is refused beside the declaration.
        with self.assertRaisesRegex(ValueError, ps.IMPORT_REFUSAL):
            ps.validate(source())
        ps.validate(source(leaf(VALUE)))

    def test_the_refusal_text_names_the_form_among_the_shipped_ones(self):
        # Fails if a participant is told the form does not exist (the shipped list is the source of truth for the refusal).
        self.assertIn(VALUE, ps.LEAF_SHIPPED_ONLY)


class Refusals(unittest.TestCase):
    def refused(self, text, anchor, leading=ps.LEAF_REFUSAL):
        with self.assertRaises(ValueError) as caught:
            ps.declared_leaf(text)
        self.assertTrue(str(caught.exception).startswith(leading), str(caught.exception))
        self.assertIn(anchor, str(caught.exception))
        with self.assertRaises(ValueError):
            ps.validate(text)

    def test_any_argument_or_other_spelling_is_refused(self):
        # Fails if the form takes a method or a ceiling the compiled object cannot carry, or is read through a wrapper.
        for value in (f"{VALUE} .fallback", f"{VALUE} 1", f"{VALUE} {CEILING}", f"({VALUE})", f".{ps.SHELL_LEAF_CTOR}Extra",
                      f".{ps.SHELL_LEAF_CTOR.lower()}", f"Shor.PhaseLeaf.{ps.SHELL_LEAF_CTOR} .direct"):
            self.refused(source(leaf(value)), "line ")
        for text in (source("private " + leaf(VALUE)), source("def submittedPhaseLeaf : Shor.PhaseLeaf :=\n  " + VALUE),
                     source(leaf(VALUE) + " -- x\ndef y := submittedPhaseLeaf")):
            self.refused(text, "line ")

    def test_a_second_declaration_is_refused(self):
        # Fails if the shell leaf may be declared twice, or beside the explicit default declaration.
        self.refused(source(leaf(VALUE), leaf(VALUE)), "line 7")
        self.refused(source(leaf(".rotations .rossSelinger"), leaf(VALUE)), "declared twice")
        self.refused(source(leaf(VALUE), leaf(".uniform")), "line 7")

    def test_the_ptp_board_is_refused_by_its_own_class(self):
        # Fails if a PhaseTripleProduct file may declare the shell leaf (a PhaseProduct construction).
        self.refused(source(leaf(VALUE), board="PTPPolicySubmission"), f"{CLS}-ptp")

    def test_catalytic_b2_beside_it_is_refused_as_two_leaves(self):
        # Fails if the shell leaf is admitted beside catalyticB2, which is the uniform leaf: a run has one leaf.
        self.refused(source(leaf(VALUE), B2), "R:leaf-twice")
        self.refused(source(B2, leaf(VALUE)), "R:leaf-twice")

    def test_an_approximate_qft_driver_beside_it_is_refused_on_both_multiplications(self):
        # Fails if the pair is admitted (it is priced on neither the reference multiplication nor the hybrid's cuts).
        head = HEAD + AQFT_IMPORT
        self.refused(source(leaf(VALUE), DRIVER, head=head), f"{CLS}-aqft")
        hybrid_head = head + CMP_IMPORT
        self.refused(source(leaf(VALUE), DRIVER, HYBRID, head=hybrid_head), f"{CLS}-aqft")


class Designs(unittest.TestCase):
    MEASURED = "def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }"
    FULL = HEAD + "import ForShor.ShorVerification.Framework.FullRunDesign\n"

    def design(self, body):
        return f"def submittedFullRunDesign : Shor.FullRunDesign := {body}"

    def refused(self, body, anchor):
        with self.assertRaises(ValueError) as caught:
            ps.validate(source(self.MEASURED, self.design(body), leaf(VALUE), head=self.FULL))
        self.assertIn(anchor, str(caught.exception))

    def test_a_topology_or_a_catalytic_step_beside_it_is_refused(self):
        # Fails if the shell leaf is admitted beside a design that builds its own multiplier or a catalytic step.
        self.refused("{ multiplier := .quotientStream }", "R:leaf-design")
        self.refused("{ step4 := some .selectiveKick }", "R:leaf-design")
        self.refused(f"{{ step4 := some (.catalytic {CEILING}) }}", f"{CLS}-design")

    def test_a_synthesis_method_design_beside_it_is_admitted(self):
        # Fails if a method on a step or a family's rotations (the board's own constructions) is refused beside the leaf.
        for body in ("{ data := some ⟨.catalytic, .exact⟩ }", "{ data := some ⟨.catalytic, .exact⟩, workRotations := some .fallback }",
                     "{ step2 := some .fallback }", "{ step2 := some .rossSelinger }", "{ dataRotations := some .direct }"):
            ps.validate(source(self.MEASURED, self.design(body), leaf(VALUE), head=self.FULL))

    def test_the_hybrid_and_the_coherent_readout_admit_it(self):
        # Fails if the shell leaf is refused on a route it is priced on.
        head = HEAD + CMP_IMPORT
        ps.validate(source(leaf(VALUE)))
        ps.validate(source(HYBRID, leaf(VALUE), head=head))
        ps.validate(source(self.MEASURED, HYBRID, leaf(VALUE), head=head))


if __name__ == "__main__":
    unittest.main()
