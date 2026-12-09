"""The gate names two refusals Lean makes at build (audit-fix F-6): a catalytic QFT choice on a family whose own rotation backend
names a synthesis method (`Shor.OptIn.fallbackNotCatalytic`, `R:fallback-catalytic`), and an approximate-QFT driver role beside a
design family set to a non-default choice (`Shor.OptIn.aqftNotStacked`, `R:aqft-stacked`). The controls beside each are shapes
Lean accepts and the gate keeps admitting."""
import unittest

import policy_source as ps

HEAD = ('import ForShor.ShorVerification.Framework.ToomCookTable\nimport ForShor.ShorVerification.Framework.Policy\n'
        'import ForShor.ShorVerification.Submission.Decide\n')
COMPARATOR_IMPORT = 'import ForShor.ShorVerification.Framework.ComparatorChoice\n'
FULL_RUN_IMPORT = 'import ForShor.ShorVerification.Framework.FullRunDesign\n'
HYBRID = 'def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid\n'
MEASURED = 'def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }\n'
DESIGN = 'def submittedFullRunDesign : Shor.FullRunDesign :=\n  {{ {} }}\n'
DRIVER = 'def submittedAqftDriver : Shor.AqftDriver := {{ {} }}\n'
CAT = 'some ⟨.catalytic, .exact⟩'
APPROX = 'some ⟨.rossSelinger, .approximate ⟨25, 5, by decide, by decide, by decide⟩⟩'
RS = 'some ⟨.rossSelinger, .exact⟩'


def src(body):
    head = HEAD + (COMPARATOR_IMPORT if 'submittedComparator' in body else '') + FULL_RUN_IMPORT
    return f'{head}namespace PolicySubmission\n{body}\nend PolicySubmission\n'


def refused(test, source, rule):
    with test.assertRaises(ValueError) as caught:
        ps.validate(source)
    test.assertIn(rule, str(caught.exception))
    test.assertIn('line ', str(caught.exception))


class FallbackNotCatalytic(unittest.TestCase):
    def test_a_catalytic_family_with_a_method_on_its_rotations_is_refused_by_name(self):
        for fam, readout in (('exponent', ''), ('exponent', HYBRID), ('data', MEASURED), ('work', MEASURED + HYBRID),
                             ('comparator', MEASURED + HYBRID)):
            for method in ('fallback', 'mixedFallback', 'direct'):
                with self.subTest(family=fam, method=method, beside=readout[:40]):
                    refused(self, src(readout + DESIGN.format(f'{fam} := {CAT}, {fam}Rotations := some .{method}')), 'R:fallback-catalytic')

    def test_the_hybrid_coherent_exponent_shape_the_audit_found(self):
        value = (f'exponent := some ⟨.catalytic, .approximate ⟨25, 5, by decide, by decide, by decide⟩⟩, data := {CAT}, work := {CAT}, '
                 f'comparator := {CAT}, exponentRotations := some .fallback')
        refused(self, src(HYBRID + DESIGN.format(value)), 'R:fallback-catalytic')

    def test_what_lean_accepts_stays_accepted(self):
        for fam, readout in (('exponent', HYBRID), ('data', MEASURED), ('work', MEASURED + HYBRID)):
            for value in (f'{fam} := {CAT}', f'{fam}Rotations := some .fallback', f'{fam} := {RS}, {fam}Rotations := some .fallback',
                          f'{fam} := {CAT}, {fam}Rotations := some .rossSelinger'):
                with self.subTest(value=value, beside=readout[:40]):
                    ps.validate(src(readout + DESIGN.format(value)))
        # a catalytic family and ANOTHER family's method: the rule is per family
        ps.validate(src(MEASURED + DESIGN.format(f'data := {CAT}, workRotations := some .fallback')))


class AqftNotStacked(unittest.TestCase):
    def test_a_driver_role_beside_its_family_with_a_non_default_choice_is_refused_by_name(self):
        for role, fam in (('work', 'work'), ('dataCarry', 'data'), ('scratch', 'scratch')):
            for choice in (CAT, APPROX):
                with self.subTest(role=role, choice=choice[:24]):
                    source = src(MEASURED + DRIVER.format(f'{role} := .directCT 85') + DESIGN.format(f'{fam} := {choice}'))
                    refused(self, source, 'R:aqft-stacked')

    def test_the_hybrid_driver_shape_the_audit_found(self):
        source = src(MEASURED + HYBRID + DRIVER.format('work := .directCT 85') + DESIGN.format(f'work := {CAT}, comparator := {CAT}'))
        refused(self, source, 'R:aqft-stacked')
        coherent = src(HYBRID + DRIVER.format('work := .directCT 85') + DESIGN.format(f'work := {CAT}, exponent := {CAT}'))
        refused(self, coherent, 'R:aqft-stacked')

    def test_what_lean_accepts_stays_accepted(self):
        # the other family, the default choice, an exact driver, no driver
        ps.validate(src(MEASURED + DRIVER.format('work := .directCT 85') + DESIGN.format(f'data := {CAT}')))
        ps.validate(src(MEASURED + DRIVER.format('work := .directCT 85') + DESIGN.format(f'work := {RS}')))
        ps.validate(src(MEASURED + DRIVER.format('work := .exact') + DESIGN.format(f'work := {CAT}')))
        ps.validate(src(MEASURED + DESIGN.format(f'work := {CAT}')))
        ps.validate(src(MEASURED + HYBRID + DRIVER.format('work := .directCT 85') + DESIGN.format(f'data := {CAT}, comparator := {CAT}')))


if __name__ == '__main__':
    unittest.main()
