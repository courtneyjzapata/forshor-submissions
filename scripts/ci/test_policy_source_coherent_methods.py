"""Beside the coherent readout a full-run design may hold synthesis methods (freeing G2) and, beside them, QFT families and the
exponent family (G1); beside the HRS-PP-hybrid the standing refusals that name the hybrid's own construction stay.

Lean decides validity; the gate is lexical. What stays refused is what is about the hybrid, not about the readout: a method on
Step 4, a catalytic phase-product step (the hybrid removes Step 4's product), the scratch family and its rotation backend (the
hybrid has no scratch register), and a catalytic step together with a method (the two are not priced together)."""
import unittest

import policy_source as ps

HEAD = ('import ForShor.ShorVerification.Framework.ToomCookTable\nimport ForShor.ShorVerification.Framework.Policy\n'
        'import ForShor.ShorVerification.Submission.Decide\nimport ForShor.ShorVerification.Framework.ComparatorChoice\n'
        'import ForShor.ShorVerification.Framework.FullRunDesign\n')
HYBRID = 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
MEASURED = 'def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }\n'
DESIGN = 'def submittedFullRunDesign : Shor.FullRunDesign :=\n  {{ {} }}\n'


def src(body, head=HEAD):
    return f'{head}namespace PolicySubmission\n{body}\nend PolicySubmission\n'


class CoherentHybridMethods(unittest.TestCase):
    def test_methods_alone_are_admitted(self):
        for value in ('synthesis := some .fallback', 'comparatorRotations := some .mixedFallback',
                      'dataRotations := some .direct, workRotations := some .fallback',
                      'step1 := some .fallback, step2 := some .direct, step5 := some .mixedFallback',
                      'synthesis := some .direct, step2 := some .fallback, comparatorRotations := some .rossSelinger'):
            with self.subTest(value=value):
                source = src(HYBRID + DESIGN.format(value))
                ps.validate(source)
                self.assertTrue(ps.declared_full_run(source))
                self.assertTrue(ps.declared_coherent_design(source))

    def test_the_same_methods_beside_the_measured_readout_are_unchanged(self):
        source = src(MEASURED + HYBRID + DESIGN.format('synthesis := some .fallback, step5 := some .direct'))
        ps.validate(source)
        self.assertFalse(ps.declared_coherent_design(source))

    def test_what_is_about_the_hybrid_beside_the_coherent_hybrid_stays_refused(self):
        for value, cause in (('step2 := some (.catalytic ⟨1, 3, by decide, by decide, by decide⟩)', 'catalytic phase-product step'),
                             ('scratchRotations := some .fallback, synthesis := some .fallback', 'scratchRotations')):
            with self.subTest(value=value):
                with self.assertRaises(ValueError) as caught:
                    ps.validate(src(HYBRID + DESIGN.format(value)))
                self.assertIn(cause, str(caught.exception))

    def test_freed_combinations_beside_the_coherent_hybrid_are_admitted(self):
        for value in ('step4 := some .rossSelinger, synthesis := some .fallback',
                      'data := some ⟨.catalytic, .exact⟩, synthesis := some .fallback',
                      'exponent := some ⟨.catalytic, .exact⟩, synthesis := some .fallback',
                      'exponentRotations := some .fallback', 'synthesis := some .rossSelinger'):
            with self.subTest(value=value):
                source = src(HYBRID + DESIGN.format(value))
                ps.validate(source)
                self.assertTrue(ps.declared_coherent_design(source))

    def test_a_literal_of_explicit_defaults_is_the_plain_row_and_names_no_entry(self):
        # Fails if the lexical design test (which makes a file name a PhaseProduct entry) counts a literal the archive does not: such a
        # file would be built, then refused at the publisher as R:pp-input-unused.
        head = HEAD.replace('import ForShor.ShorVerification.Framework.ComparatorChoice\n', '')
        for value in ('synthesis := some .rossSelinger', 'step2 := some .rossSelinger', 'dataRotations := some .rossSelinger',
                      'exponent := some ⟨.rossSelinger, .exact⟩', 'step1 := some .rossSelinger, step5 := some .rossSelinger'):
            with self.subTest(value=value):
                source = src(DESIGN.format(value), head=head)
                self.assertTrue(ps.declared_coherent_design(source), "routing still reads a design")
                self.assertFalse(ps.declared_order_finding_design(source))
        for value in ('step2 := some .rossSelinger, synthesis := some .fallback', 'exponent := some ⟨.catalytic, .exact⟩'):
            with self.subTest(value=value):
                self.assertTrue(ps.declared_order_finding_design(src(DESIGN.format(value), head=head)))
        # beside the comparator the file is a design whatever the literal holds
        self.assertTrue(ps.declared_order_finding_design(src(HYBRID + DESIGN.format('synthesis := some .rossSelinger'))))

    def test_the_coherent_reference_run_admits_methods(self):
        head = HEAD.replace('import ForShor.ShorVerification.Framework.ComparatorChoice\n', '')
        for value in ('synthesis := some .fallback', 'dataRotations := some .direct', 'step1 := some .fallback',
                      'exponentRotations := some .fallback', 'scratchRotations := some .fallback'):
            with self.subTest(value=value):
                source = f'{head}namespace PolicySubmission\n{DESIGN.format(value)}\nend PolicySubmission\n'
                ps.validate(source)
                self.assertTrue(ps.declared_coherent_design(source))

    def test_a_catalytic_step_together_with_a_method_stays_refused_on_the_reference_run(self):
        head = HEAD.replace('import ForShor.ShorVerification.Framework.ComparatorChoice\n', '')
        value = 'step2 := some (.catalytic ⟨1, 3, by decide, by decide, by decide⟩), step1 := some .fallback'
        with self.assertRaisesRegex(ValueError, 'together with a synthesis method'):
            ps.validate(f'{head}namespace PolicySubmission\n{DESIGN.format(value)}\nend PolicySubmission\n')

    def test_the_measured_readout_keeps_its_exponent_refusals(self):
        head = HEAD.replace('import ForShor.ShorVerification.Framework.ComparatorChoice\n', '')
        for value in ('exponentRotations := some .fallback', 'exponent := some ⟨.catalytic, .exact⟩'):
            with self.subTest(value=value), self.assertRaisesRegex(ValueError, 'exponent'):
                ps.validate(f'{head}namespace PolicySubmission\n{MEASURED}{DESIGN.format(value)}\nend PolicySubmission\n')


if __name__ == '__main__':
    unittest.main()
