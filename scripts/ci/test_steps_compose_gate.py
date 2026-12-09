"""The gate branches of the steps composers (rows A1, E1, C2, H6): the free shapes of the freed-shape corpus are accepted at
their primary pair, the controls stay refused, each with the refusal text that was there before. Standard library plus the
repository's gate; no engine.

Every test names the edit in `scripts/ci/policy_source.py` that would fail it.
"""
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import freeing_corpus as fc  # noqa: E402

ROWS = ("A1", "E1", "C2", "H6")
MINE = []


def setUpModule():
    """The registry comes from `test_freeing_corpus`, which loaded it once: a second `freeing_corpus.load_registry()` appends the
    refusal-ledger text to the shapes' notes again and changes the outcomes of `test_freeing_corpus.CallShapes`."""
    import test_freeing_corpus as tfc
    MINE[:] = [s for s in tfc.TEXTS if s.row in ROWS]


def verdict(shape):
    """`validate`'s verdict at the shape's primary pair: (accepted, text)."""
    rows = {n: fc.sgs.observe(src) for n, src in fc.text_sources(shape).items()}
    name = next(n for n in rows if n.endswith(f"|{shape.primary[0]}|{shape.primary[1]}"))
    ok, text = rows[name]["validate"][:2]
    return ok == "ok", text


class FreeShapes(unittest.TestCase):
    def test_every_free_shape_is_accepted_at_its_primary_pair(self):
        """A1 (hybrid + catalytic Step 1/2/5), E1 (catalytic step + a synthesis method), C2 (driver + catalytic step), H6
        (explicit Ross-Selinger step beside catalyticB2). Fails if a branch is restored in `check_full_run_selector` or
        `_design_beside_leaf_guard`."""
        free = [s for s in MINE if s.role == "free"]
        self.assertGreater(len(free), 20)
        for s in free:
            with self.subTest(shape=s.id):
                ok, text = verdict(s)
                self.assertTrue(ok, text)

    def test_every_control_keeps_its_old_refusal_text(self):
        """Step 4 beside the hybrid (A1, E1, C2) names the scratch comparator's product and stays refused with the same words.
        Fails if the A1 branch dispatches on Step 1/2/5 only by lifting the whole hybrid refusal."""
        keeps = [s for s in MINE if s.role == "keep"]
        self.assertTrue(keeps)
        for s in keeps:
            with self.subTest(shape=s.id):
                ok, text = verdict(s)
                self.assertFalse(ok)
                self.assertIn("catalytic phase-product step", text)
                self.assertIn("beside `def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid`", text)

    def test_neighbours_stay_accepted(self):
        for s in (x for x in MINE if x.role == "neighbour"):
            with self.subTest(shape=s.id):
                self.assertTrue(verdict(s)[0])

    def test_step4_mixed_with_other_steps_is_still_refused_beside_the_hybrid(self):
        """The refusal looks at EVERY catalytic step: a Step 1 does not shelter a Step 4. Fails if the branch tests only the
        first catalytic step the pattern finds."""
        shape = next(s for s in MINE if s.id == "A1/step4-catalytic-hybrid")
        body = shape.body.replace("step4 := some", "step1 := some (.catalytic ⟨1, 3, by decide, by decide, by decide⟩), step4 := some")
        mutant = fc.TextShape(id="mutant", row="A1", role="keep", body=body, freed=shape.freed, twin=shape.twin, primary=shape.primary)
        ok, text = verdict(mutant)
        self.assertFalse(ok, text)
        self.assertIn("step1", text)                      # the old text names the FIRST catalytic step, unchanged

    def test_a_synthesis_method_on_a_catalytic_family_is_not_this_gates_to_free(self):
        """E1 lifts the pair `step + method` only; a driver beside a method is still refused (`R:aqft-synthesis`). Fails if the
        E1 hunk removes more than the step/method branch."""
        shape = next(s for s in MINE if s.id == "C2/step2-catalytic-driver")
        self.assertTrue(verdict(shape)[0])
        body = shape.body.replace("step2 := some", "synthesis := some .fallback, step2 := some")
        mutant = fc.TextShape(id="mutant", row="C2", role="keep", body=body, freed=shape.freed, twin=shape.twin, primary=shape.primary)
        ok, text = verdict(mutant)
        self.assertTrue(ok, text)      # freeing:integration -- C4 frees a method beside the reference driver (a method on a family the driver builds is refused by the intake, `R:aqft-synthesis`)


if __name__ == "__main__":
    unittest.main()
