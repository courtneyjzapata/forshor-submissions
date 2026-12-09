"""The live answers of the freed-shape corpus for rows G1, G2 and G3 (workstream `co`): every call shape of the three rows is run
against THIS tree and its outcome is compared with the expected one, and the text shapes' flips are the ones the plan declares.

`test_freeing_corpus` compares the shapes with the BASE commit's recorded outcomes and stands down once a row has landed; this file
holds the other half: what each shape answers after the row. A `free` shape is accepted where the freed refusal sat in the intake
or the gate, and where the refusal sits in a frozen function (`qft_overlay.project`, `comparator_overlay.check_design`,
`fallback_overlay.split_rotations`) that function still refuses the shape by its old id and the freed price is made by the new module
that the pricing dispatch routes the shape to (`coherent_design_overlay`, `coherent_synthesis`, `coherent_leaf_overlay`; priced in
`export_v2/pytests/test_coherent_freeing.py`). Controls (`keep`) stay refused by their old ids; neighbours stay accepted.

    python -m unittest scripts/ci/test_freeing_co_rows.py   (needs the vendored engine for the engine-bound shapes)
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import freeing_corpus as fc  # noqa: E402
import freeing_pre_free as pf  # noqa: E402

TEXTS, CALLS = fc.load_registry()
ROWS = ("G1", "G2", "G3")

#: shape id -> ("accepted", None) or ("refused", the id the frozen refusal site still emits)
EXPECTED = {
    # G1: freed at the intake; the frozen overlay functions still refuse (the dispatch routes around them)
    "G1/intake-coherent-data-family": ("accepted", None),
    "G1/intake-coherent-exponent-and-work": ("accepted", None),
    "G1/intake-coherent-catalytic-step": ("accepted", None),
    "G1/intake-coherent-exponent-and-catalytic-step": ("accepted", None),
    "G1/intake-hybrid-coherent-exponent-and-data": ("accepted", None),
    "G1/intake-hybrid-coherent-comparator-family": ("refused", None),      # freeing:integration -- Lean's coherentWideOnly has no form without the exponent family (item c)
    "G1/overlay-hybrid-coherent-data-family": ("refused", "R:semiclassical"),
    "G1/overlay-hybrid-coherent-exponent-and-data": ("refused", "R:semiclassical"),
    "G1/overlay-reference-coherent-catalytic-step": ("refused", None),
    "G1/overlay-reference-coherent-exponent-and-step": ("refused", None),
    # controls
    "G1/intake-coherent-profile-selection": ("refused", None),
    "G1/overlay-hybrid-coherent-scratch-family": ("refused", "R:cmp-scratch-family"),
    # neighbours
    "G1/intake-coherent-exponent-printed": ("accepted", None),
    "G1/overlay-hybrid-coherent-exponent-alone": ("accepted", None),
    "G1/overlay-reference-coherent-exponent-alone": ("accepted", None),
    # G2
    "G2/split-exponent-rotations-hybrid": ("refused", "R:fallback-exponent"),
    "G2/split-exponent-rotations-reference": ("refused", "R:fallback-exponent"),
    "G2/intake-coherent-hybrid-exponent-rotations": ("accepted", None),
    "G2/intake-coherent-hybrid-exponent-family-and-method": ("accepted", None),
    "G2/intake-coherent-reference-global-method": ("accepted", None),
    "G2/intake-coherent-reference-data-rotations": ("accepted", None),
    "G2/intake-coherent-reference-exponent-rotations": ("accepted", None),
    "G2/split-scratch-rotations-hybrid": ("refused", "R:cmp-scratch-family"),
    "G2/intake-coherent-hybrid-global-method": ("accepted", None),
    "G2/split-data-rotations-reference": ("accepted", None),
}


def engine():
    try:
        from export_v2 import engine as e
        e.load()
        return True
    except Exception:                                               # noqa: BLE001  an environment without the vendored engine
        return False


class LiveCallShapes(unittest.TestCase):
    def test_every_call_shape_of_the_rows_has_an_expected_outcome(self):
        ours = {s.id for s in CALLS if s.row in ROWS}
        self.assertEqual(ours, set(EXPECTED), "a shape was added or removed: record what it answers after the row")

    def test_the_live_outcome_of_every_call_shape(self):
        for s in CALLS:
            if s.row not in ROWS:
                continue
            with self.subTest(shape=s.id):
                if s.needs_engine and not engine():
                    continue
                got = fc.run_call(s)
                want, cls = EXPECTED[s.id]
                self.assertEqual(got["outcome"], want, f"{s.id}: {got.get('msg', '')[:160]}")
                if cls:
                    self.assertEqual(got.get("id"), cls, got.get("msg", "")[:160])

    def test_controls_stay_refused_and_neighbours_stay_accepted(self):
        for s in CALLS:
            if s.row in ROWS and s.role in ("keep", "neighbour"):
                with self.subTest(shape=s.id):
                    if s.needs_engine and not engine():
                        continue
                    self.assertEqual(fc.run_call(s)["outcome"], "refused" if s.role == "keep" else "accepted")

    def test_a_control_would_be_caught_if_it_were_freed(self):
        """Negative control for the check above: with the export gate made to accept every selection the profile control turns
        into an acceptance, which the expected table reports."""
        from unittest import mock
        if not engine():      # freeing:integration -- hosted CI installs pytest only: the intake needs the engine's imports
            self.skipTest("needs the vendored engine")
        import intake_v2
        s = next(x for x in CALLS if x.id == "G1/intake-coherent-profile-selection")
        self.assertEqual(fc.run_call(s)["outcome"], "refused")
        with mock.patch.object(intake_v2, "check_coherent_full_run_export", lambda *a, **k: None), \
                mock.patch.object(intake_v2, "check_measured_full_run_export", lambda *a, **k: None, create=True):
            freed = fc.run_call(s)["outcome"]
        self.assertEqual(freed, "accepted")
        self.assertNotEqual(freed, EXPECTED[s.id][0])


class LiveTextShapes(unittest.TestCase):
    def test_the_declared_flips_of_the_rows_are_exactly_what_the_gate_does(self):
        """`freeing_pre_free` over the main corpus and the freed corpus: the rows' flips, text changes and site changes are the
        whole difference from the baseline (nothing undeclared, nothing declared that did not happen)."""
        base = pf.load_surface()
        rows_base, rows_now = dict(base["surface"]), pf.surface()
        extra_base, extra_now = pf.extra_surfaces()
        rows_base.update(extra_base)
        rows_now.update(extra_now)
        flips = pf.load_flips()      # freeing:integration -- every row's declarations together are the whole difference on the merged tree
        report = pf.diff(rows_base, rows_now, flips, base["refusalSites"], pf.refusal_sites())
        mine = {k: v for k, v in report.items() if v}
        self.assertEqual(mine, {}, {k: v[:5] for k, v in mine.items()})

    def test_the_gate_flips_the_corpus_shapes_of_the_rows_and_no_control(self):
        flips = [r for r in pf.load_flips()["rows"] if r["row"] in ROWS]
        sources = {f["source"] for r in flips for f in r.get("flips", [])}
        self.assertTrue(any(src.startswith("extra|G1/") for src in sources))
        self.assertTrue(any(src.startswith("extra|G2/") for src in sources))
        self.assertTrue(any(src.startswith("extra|G3/") for src in sources))
        controls = {t.id for t in TEXTS if t.row in ROWS and t.role in ("keep", "neighbour")}
        for src in sources:
            self.assertNotIn(src.split("|")[1], controls, f"{src}: a control is declared as a flip")


class SourceGateStepBesideMethod(unittest.TestCase):
    """Lean has no body for a catalytic step together with a method: the source gate refuses the pair for every method field,
    the exponent's included (`exponentRotations`); a step beside the exponent FAMILY stays accepted, and a step alone keeps the old
    refusal (Lean `coherentOffered` does not offer it)."""
    HEAD = ('import ForShor.ShorVerification.Framework.ToomCookTable\nimport ForShor.ShorVerification.Framework.Policy\n'
            'import ForShor.ShorVerification.Submission.Decide\nimport ForShor.ShorVerification.Framework.FullRunDesign\n')
    STEP = 'step2 := some (.catalytic \u27e81, 3, by decide, by decide, by decide\u27e9)'

    def verdict(self, fields):
        import policy_source as ps
        body = f'def submittedFullRunDesign : Shor.FullRunDesign :=\n  {{ {fields} }}\n'
        try:
            ps.validate(f'{self.HEAD}namespace PolicySubmission\n{body}\nend PolicySubmission\n')
        except ValueError as error:
            return str(error)
        return None

    def test_a_step_beside_any_method_field_is_refused(self):
        for method in ("exponentRotations := some .fallback", "dataRotations := some .fallback",
                       "synthesis := some .fallback", "step1 := some .direct"):
            with self.subTest(method=method):
                self.assertIn("together with a synthesis method", self.verdict(f"{self.STEP}, {method}") or "")

    def test_the_controls_stay_accepted(self):
        # a step alone is not a design Lean offers on the coherent run (`coherentOffered`): the old refusal stands
        self.assertIn("accepted only beside the semiclassical readout", self.verdict(self.STEP) or "")
        self.assertIsNone(self.verdict("exponentRotations := some .fallback"))
        self.assertIsNone(self.verdict(f"{self.STEP}, exponent := some \u27e8.catalytic, .exact\u27e9"))


if __name__ == "__main__":
    unittest.main()
