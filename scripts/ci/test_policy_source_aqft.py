"""The source gate recognises `submittedAqftDriver` in one form, and imports the driver framework only beside it.

Lean decides validity (`PolicyCheck`'s `R:aqft-*` rules); the gate is lexical. These sources are the two templates the
ForShor-side end-to-end runs compiled, with the import list the gate admits."""
import unittest

import policy_source as ps

HEAD = ('import ForShor.ShorVerification.Framework.ToomCookTable\nimport ForShor.ShorVerification.Framework.Policy\n'
        'import ForShor.ShorVerification.Submission.Decide\n')
AQFT = 'import ForShor.ShorVerification.Framework.AqftDriver\n'
CMP = 'import ForShor.ShorVerification.Framework.ComparatorChoice\n'
MEASURED = 'def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }\n'


def src(head, body):
    return f'{head}namespace PolicySubmission\n{body}\nend PolicySubmission\n'


class AqftGate(unittest.TestCase):
    def test_reference_driver_is_recognised(self):
        s = src(HEAD + AQFT, MEASURED + 'def submittedAqftDriver : Shor.AqftDriver := { work := .directCT 85, dataCarry := .classic 60 }')
        ps.validate(s)
        self.assertTrue(ps.declared_aqft(s))

    def test_hybrid_driver_is_recognised(self):
        s = src(HEAD + AQFT + CMP, MEASURED + 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
                'def submittedAqftDriver : Shor.AqftDriver := { work := .directCT 85, dataCarry := .arithmeticCT 85 }')
        ps.validate(s)
        self.assertTrue(ps.declared_aqft(s))
        self.assertTrue(ps.declared_comparator(s))

    def test_all_exact_driver_is_omission(self):
        for body in ('def submittedAqftDriver : Shor.AqftDriver := { }',
                     'def submittedAqftDriver : Shor.AqftDriver := { work := .exact, scratch := Shor.AqftChoice.exact }'):
            s = src(HEAD + AQFT, body)
            ps.validate(s)
            self.assertFalse(ps.declared_aqft(s))
        self.assertFalse(ps.declared_aqft(src(HEAD, '')))

    def test_the_import_needs_the_declaration(self):
        with self.assertRaisesRegex(ValueError, 'imports ForShor.ShorVerification.Framework.AqftDriver, which a submission'):
            ps.validate(src(HEAD + AQFT, ''))

    def test_other_forms_are_refused_by_name(self):
        for body in ('def submittedAqftDriver : Shor.AqftDriver := { work := .classic m }',
                     'def submittedAqftDriver : Shor.AqftDriver :=\n  { work := .classic 5 }',
                     'private def submittedAqftDriver : Shor.AqftDriver := { work := .classic 5 }',
                     'def submittedAqftDriver : Shor.AqftDriver := { exponent := .classic 5 }',
                     'def submittedAqftDriver : Shor.AqftDriver := { work := .classic 5 }\n'
                     'def submittedAqftDriver2 := submittedAqftDriver',
                     'def x := submittedAqftDriver'):
            with self.subTest(body=body), self.assertRaisesRegex(ValueError, ps.AQFT_REFUSAL):
                ps.validate(src(HEAD + AQFT, body))


FULL = 'import ForShor.ShorVerification.Framework.FullRunDesign\n'
DRIVER = 'def submittedAqftDriver : Shor.AqftDriver := { work := .classic 5 }\n'
DESIGN = 'def submittedFullRunDesign : Shor.FullRunDesign :=\n  {{ {} }}\n'


class AqftBesideTheOtherOptIns(unittest.TestCase):
    """The driver beside a catalytic phase-product step or a synthesis method is refused by name (Lean's
    `aqftCatalyticStep` / `aqftSynthesis`); beside a QFT design on another family, or an explicit Ross-Selinger
    rotation backend (the default, not a method), it is admitted."""

    # freeing:C2 freeing:C4 -- `test_refused_pairs` stood here: both pairs it held (a catalytic step, a synthesis method beside the
    # reference driver) are priced now (`steps_compose.project_driver`, `aqft_expected`); their text is in the admitted pairs below.

    def test_admitted_pairs(self):
        # freeing C4: a synthesis method beside the reference driver is priced on the driver-patched census (a method on a
        # family a driver role builds is refused by the intake and by Lean, not by this lexical gate)
        for value in ('data := some ⟨.catalytic, .exact⟩', 'dataRotations := some .rossSelinger', 'synthesis := some .fallback',
                      'dataRotations := some .direct', 'step5 := some .mixedFallback'):
            with self.subTest(value=value):
                ps.validate(src(HEAD + AQFT + FULL, MEASURED + DRIVER + DESIGN.format(value)))
        # freeing:C2 begin
        # a catalytic Step 1, 2, 4 or 5 beside the driver is one division of the pool (export_v2.steps_compose.project_driver)
        cat = '.catalytic ⟨1, 3, by decide, by decide, by decide⟩'
        for value in (f'step2 := some ({cat})', f'step5 := some ({cat})', f'step1 := some ({cat}), step4 := some ({cat})'):
            with self.subTest(value=value):
                ps.validate(src(HEAD + AQFT + FULL, MEASURED + DRIVER + DESIGN.format(value)))
        # on the hybrid the driver is its cuts: a catalytic Step 1, 2 or 5 beside them is admitted, Step 4 keeps its refusal
        hybrid = 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
        for value in (f'step2 := some ({cat})', f'step1 := some ({cat}), step5 := some ({cat})'):
            with self.subTest(hybrid=value):
                ps.validate(src(HEAD + AQFT + CMP + FULL, MEASURED + hybrid + DRIVER + DESIGN.format(value)))
        with self.assertRaisesRegex(ValueError, 'catalytic phase-product step'):
            ps.validate(src(HEAD + AQFT + CMP + FULL, MEASURED + hybrid + DRIVER + DESIGN.format(f'step4 := some ({cat})')))
        # freeing:C2 end
        # freeing:integration: a catalytic step AND a global method beside the reference driver (C2 x C4): both rows are lifted, so the
        # pair is admitted; it is priced by `aqft_expected` on the driver block that already carries the step (the global method's
        # rest is the driver-patched census less the step's sites; checked against a hand ledger in `test_freeing_integration`)
        ps.validate(src(HEAD + AQFT + FULL, MEASURED + DRIVER + DESIGN.format(f'step2 := some ({cat}), synthesis := some .fallback')))
        # without the driver, the same methods are admitted
        ps.validate(src(HEAD + FULL, MEASURED + DESIGN.format('synthesis := some .fallback')))

    def test_methods_beside_a_driver_on_the_hybrid(self):
        """On the hybrid the driver is its cuts, carved from the pool once: a synthesis method is admitted beside it
        (Steps 1, 2 and 5, the comparator, data and work families, the global method), a catalytic Step 1, 2 or 5 is too (the cuts and the steps in one pool), a
        catalytic Step 4 is not, and a Step 4 method is admitted (a method on the hybrid's P4 sites)."""
        hybrid = 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
        head = HEAD + AQFT + CMP + FULL
        for value in ('synthesis := some .fallback', 'comparatorRotations := some .mixedFallback',
                      'dataRotations := some .direct', 'step1 := some .fallback, step5 := some .direct',
                      'synthesis := some .direct, step2 := some .mixedFallback'):
            with self.subTest(value=value):
                ps.validate(src(head, MEASURED + hybrid + DRIVER + DESIGN.format(value)))
        # freeing:C2 begin
        ps.validate(src(head, MEASURED + hybrid + DRIVER + DESIGN.format(
            'step2 := some (.catalytic ⟨1, 3, by decide, by decide, by decide⟩)')))
        with self.assertRaisesRegex(ValueError, 'catalytic phase-product step'):
            ps.validate(src(head, MEASURED + hybrid + DRIVER + DESIGN.format(
                'step4 := some (.catalytic ⟨1, 3, by decide, by decide, by decide⟩)')))
        # freeing:C2 end
        ps.validate(src(head, MEASURED + hybrid + DRIVER + DESIGN.format('step4 := some .fallback')))      # freeing:A2

    def test_a_step4_method_beside_the_hybrid_is_admitted_and_a_catalytic_step4_is_not(self):
        # freeing:A2 -- a method on step4 beside the hybrid is a method on its P4 sites; a catalytic step4 stays refused
        hybrid = 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
        for m in ('fallback', 'mixedFallback', 'direct'):
            with self.subTest(method=m):
                ps.validate(src(HEAD + CMP + FULL, MEASURED + hybrid + DESIGN.format(f'step4 := some .{m}')))
        with self.assertRaisesRegex(ValueError, 'catalytic phase-product step'):
            ps.validate(src(HEAD + CMP + FULL, MEASURED + hybrid + DESIGN.format(
                'step4 := some (.catalytic ⟨1, 3, by decide, by decide, by decide⟩)')))
        ps.validate(src(HEAD + CMP + FULL, MEASURED + hybrid + DESIGN.format('step2 := some .fallback, step5 := some .direct')))
        ps.validate(src(HEAD + FULL, MEASURED + DESIGN.format('step4 := some .fallback')))


if __name__ == '__main__':
    unittest.main()
