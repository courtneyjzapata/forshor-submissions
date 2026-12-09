"""Price-replay oracle tests (rule-freeing WS-V S0).

Always run: the baseline's shape, and the oracle's comparison logic with negative controls (a one-unit change of T, a rotated
rule fingerprint with and without the mask, a rotation outside the mask). Run on demand, because it re-prices every archived
head and fixture (about an hour with the engine): the replay itself, `FREEING_REPLAY=1` (and `FREEING_REPLAY_SUBSET=n`
for the first and last n/2 items), against the snapshot named by `FREEING_CORPUS`.
"""
import copy
import json
import os
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path[:0] = [str(HERE.parents[1] / "evaluation"), str(HERE.parents[1] / "scripts")]
try:
    import freeing_price_replay as fp
except Exception as e:      # pragma: no cover  (no engine importable: nothing here can run)
    raise unittest.SkipTest(f"freeing_price_replay is not importable here: {e}")

CORPUS = Path(os.environ.get("FREEING_CORPUS", fp.ROOT.parent / "corpus" / "submission-results-b08fef7"))
OLD_PIN, NEW_PIN = "3a2b878c7e6194e182e10ad9bc06dec90e027a06", "99f671f8f1d08b25c78e2b51b736c3524e3f9998"
OLD_RULE, NEW_RULE, OTHER = "a" * 64, "b" * 64, "c" * 64


def priced(rule=OLD_RULE, pin=OLD_PIN, T=1234.5, q=99, extra=None, synth=None):
    panel = {"schema": "forshor.policy/v2", "board": "full", "delta": "1e-2", "T": T, "ruleSha256": rule,
             "componentRules": {"readout": rule, "qft": "d" * 64},
             "verification": {"readout": {"verifierPin": pin, "ruleSha256": rule}}, "other": [1, 2, 3]}
    row = {"rowId": "r1", "T": T, "tKind": None, "qubits": q, "trust": {"stoMirror": "accepted", "forshorPolicy": "none",
                                                                          "cost": "python-not-proved-in-lean"}}
    if synth:
        panel["synthesisRuleSha256"] = synth
    return [{"board": "full", "delta": "1e-2", "row": row, "panel": panel, **({"extra": extra} if extra else {})}]


def item(p):
    return {"route": "receipt", "status": "priced", "error": None, "rebound": False, **fp.summarise_priced(p)}


class Comparison(unittest.TestCase):
    def setUp(self):
        self.base = {"x": item(priced())}
        self.mask = fp.Mask(["readout"], {"readout": OLD_RULE}, {"readout": NEW_RULE}, OLD_PIN, NEW_PIN)

    def diff(self, fresh_priced, mask=None):
        return fp.compare(self.base, {"x": item(fresh_priced)}, mask)

    def test_identical_replay_is_empty(self):
        self.assertEqual(self.diff(priced()), [])
        self.assertEqual(self.diff(priced(), self.mask), [])

    def test_one_unit_of_T_is_caught_with_and_without_the_mask(self):
        for mask in (None, self.mask):
            self.assertTrue(any("T" in d[1] for d in self.diff(priced(T=1235.5), mask)), mask)

    def test_a_qubit_is_caught_even_when_the_rest_is_masked(self):
        diffs = self.diff(priced(rule=NEW_RULE, pin=NEW_PIN, q=100), self.mask)
        self.assertTrue(any("qubits" in d[1] for d in diffs), diffs)

    def test_a_rotated_fingerprint_is_a_diff_unmasked_and_clean_under_the_mask(self):
        rotated = priced(rule=NEW_RULE, pin=NEW_PIN)
        self.assertTrue(self.diff(rotated))
        self.assertEqual(self.diff(rotated, self.mask), [])

    def test_a_rotation_to_the_wrong_value_is_caught_under_the_mask(self):
        self.assertTrue(self.diff(priced(rule=OTHER, pin=NEW_PIN), self.mask))

    def test_a_rotation_of_an_unmasked_component_is_caught(self):
        fresh = priced(rule=NEW_RULE, pin=NEW_PIN)
        fresh[0]["panel"]["componentRules"]["qft"] = "e" * 64
        diffs = self.diff(fresh, self.mask)
        self.assertTrue(any("qft" in d[1] for d in diffs), diffs)

    def test_a_change_outside_the_rule_surface_is_caught_under_the_mask(self):
        fresh = priced(rule=NEW_RULE, pin=NEW_PIN)
        fresh[0]["panel"]["other"] = [1, 2, 4]
        self.assertTrue(any("structure" in d[1] for d in self.diff(fresh, self.mask)))

    def test_status_and_refusal_text_changes_are_diffs(self):
        base = {"x": {"route": "receipt", "status": "refused", "error": {"msgSha256": "1", "msg": "m"}, "rebound": False}}
        self.assertEqual(fp.compare(base, base), [])
        for fresh in ({**base["x"], "status": "priced"}, {**base["x"], "error": {"msgSha256": "2", "msg": "n"}}):
            self.assertTrue(fp.compare(base, {"x": fresh}))

    def test_a_dropped_item_is_a_diff_unless_a_subset_was_asked_for(self):
        base = {"x": item(priced()), "y": item(priced())}
        fresh = {"x": item(priced())}
        self.assertEqual([d[:2] for d in fp.compare(base, fresh)], [("y", "dropped from the replay")])
        self.assertEqual(fp.compare(base, fresh, complete=False), [])

    def test_two_panels_of_one_board_and_delta_cannot_hide_each_other(self):
        two = priced() + priced(T=9.0)
        base = {"x": item(two)}
        self.assertEqual(fp.compare(base, {"x": item(two)}), [])
        swapped = priced(T=9.0) + priced()
        self.assertTrue(any("[0]" in d[1] and d[1].endswith(" T") for d in fp.compare(base, {"x": item(swapped)})))
        changed = priced() + priced(T=10.0)
        self.assertTrue(any("[1]" in d[1] for d in fp.compare(base, {"x": item(changed)})))
        self.assertTrue(any(d[1] == "panel count" for d in fp.compare(base, {"x": item(priced())})))

    def test_a_change_in_an_extra_key_of_a_priced_element_is_caught(self):
        base = {"x": item(priced(extra={"note": 1}))}
        self.assertEqual(fp.compare(base, {"x": item(priced(extra={"note": 1}))}), [])
        for mask in (None, self.mask):
            diffs = fp.compare(base, {"x": item(priced(extra={"note": 2}))}, mask)
            self.assertTrue(any("extraSha256" in d[1] for d in diffs), mask)

    def test_model_and_first_refusal_text_are_compared(self):
        base = {"x": {**item(priced()), "modelEqual": True, "rebound": True, "firstError": {"msgSha256": "1", "msg": "m"}}}
        self.assertEqual(fp.compare(base, base), [])
        self.assertTrue(fp.compare(base, {"x": {**base["x"], "modelEqual": False}}))
        self.assertTrue(fp.compare(base, {"x": {**base["x"], "firstError": {"msgSha256": "2", "msg": "n"}}}))

    def test_a_rule_that_a_pin_move_does_not_rotate_cannot_be_masked(self):
        base = {"x": item(priced(synth=OLD_RULE))}
        mask = fp.Mask(["readout"], {"readout": OLD_RULE}, {"readout": NEW_RULE}, OLD_PIN, NEW_PIN)
        diffs = fp.compare(base, {"x": item(priced(rule=NEW_RULE, pin=NEW_PIN, synth=NEW_RULE))}, mask)
        self.assertTrue(any("synthesisRuleSha256" in d[1] for d in diffs), diffs)

    def test_a_pin_string_in_a_non_pin_field_cannot_be_masked(self):
        base_p, fresh_p = priced(), priced(rule=NEW_RULE, pin=NEW_PIN)
        base_p[0]["panel"]["note"], fresh_p[0]["panel"]["note"] = OLD_PIN, NEW_PIN
        diffs = fp.compare({"x": item(base_p)}, {"x": item(fresh_p)}, self.mask)
        self.assertTrue(any("/note" in d[1] for d in diffs), diffs)

    def test_rotatable_paths(self):
        for ok in ("/panel/ruleSha256", "/a/verifierPin", "/a/forshorCommit", "/a/componentRules/readout", "/panels[0]/ruleSha256"):
            self.assertTrue(fp.rotatable_path(ok), ok)
        for bad in ("/a/note", "/a/synthesisRuleSha256", "/a/phaseRuleSha256", "/ruleSha256s", "/a/componentRulesX/y"):
            self.assertFalse(fp.rotatable_path(bad), bad)

    def test_a_mask_cannot_name_a_frozen_component_whose_fingerprint_moved(self):
        with self.assertRaises(ValueError):
            fp.Mask(["qft"], {"qft": OLD_RULE}, {"qft": NEW_RULE}, OLD_PIN, NEW_PIN, {"qft": "frozen"})
        fp.Mask(["qft"], {"qft": OLD_RULE}, {"qft": OLD_RULE}, OLD_PIN, NEW_PIN, {"qft": "frozen"})
        fp.Mask(["readout"], {"readout": OLD_RULE}, {"readout": NEW_RULE}, OLD_PIN, NEW_PIN, {"readout": "pin-literal"})

    def test_from_file_ties_the_mask_to_the_freeze_manifest(self):
        import tempfile
        if not fp._engine_ready():
            self.skipTest("the engine is not importable here")
        current = fp.current_components()
        from export_v2 import readout_overlay
        spec = Path(tempfile.mkdtemp(prefix="freeing-mask-")) / "m.json"
        spec.write_text(json.dumps({"components": ["qft"]}))
        baseline = {"ruleFingerprints": dict(current, qft="e" * 64), "pin": readout_overlay.VERIFIER_PIN}
        with self.assertRaises(ValueError):
            fp.Mask.from_file(spec, baseline)
        fp.Mask.from_file(spec, {"ruleFingerprints": current, "pin": readout_overlay.VERIFIER_PIN})
        spec.write_text(json.dumps({"components": ["readout"]}))
        self.assertEqual(len(fp.Mask.from_file(spec, {"ruleFingerprints": dict(current, readout="f" * 64),
                                                      "pin": "0" * 40}).rotations), 2)

    def test_unknown_mask_component_is_refused(self):
        with self.assertRaises(ValueError):
            fp.Mask(["tree"])

    def test_empty_mask_allows_only_equality(self):
        self.assertTrue(fp.Mask().allows("a", "a"))
        self.assertFalse(fp.Mask().allows(OLD_RULE, NEW_RULE))


class Baseline(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not fp.BASELINE.exists():
            raise unittest.SkipTest("no price baseline recorded")
        cls.base = fp.load_baseline()

    def test_shape(self):
        b = self.base
        self.assertEqual(b["schema"], fp.SCHEMA)
        self.assertEqual(b["baseCommit"], "3fb02c0d255366a9273272b5ef5e7778fa993aad")
        heads = [k for k in b["items"] if k.startswith("head:")]
        fixtures = [k for k in b["items"] if k.startswith("fixture:")]
        self.assertEqual((len(heads), len(fixtures)), (120, 37))
        self.assertEqual(sorted(k[8:] for k in fixtures), fp.fixture_names())

    def test_every_item_is_priced_refused_or_blind_with_a_reason(self):
        for key, it in self.base["items"].items():
            self.assertIn(it["status"], ("priced", "refused", "blind"), key)
            if it["status"] == "priced":
                self.assertTrue(it["panels"] and it["pricedSha256"], key)
            if it["status"] == "refused":
                self.assertTrue(it["error"]["msgSha256"], key)
            if it["status"] == "blind":
                self.assertTrue(it["blindReason"], key)

    def test_baseline_fingerprints_are_those_of_the_frozen_modules(self):
        import freeing_freeze as ff
        manifest = ff.load_manifest()["modules"]
        rules = self.base["ruleFingerprints"]
        self.assertEqual(rules["readout"], manifest[ff.EXPORT + "readout_overlay.py"]["sha256"])
        self.assertEqual(rules["qft"], manifest[ff.EXPORT + "qft_overlay.py"]["sha256"])
        self.assertEqual(rules["comparator"], manifest[ff.EXPORT + "comparator_overlay.py"]["sha256"])
        self.assertTrue(rules["readout"].startswith("85b9e94c"))


@unittest.skipUnless(os.environ.get("FREEING_REPLAY"), "set FREEING_REPLAY=1 to re-price the whole corpus (about an hour)")
class Replay(unittest.TestCase):
    def test_replay_is_byte_identical_to_the_baseline(self):
        if not CORPUS.exists():
            self.skipTest("no submission-results snapshot")
        baseline = fp.load_baseline()
        subset = int(os.environ.get("FREEING_REPLAY_SUBSET", "0")) or None
        fresh = fp.run_all(CORPUS, int(os.environ.get("FREEING_JOBS", "3")), subset)
        mask = fp.Mask.from_file(os.environ["FREEING_MASK"], baseline) if os.environ.get("FREEING_MASK") else None
        self.assertEqual(fp.compare(baseline["items"], fresh, mask), [])


if __name__ == "__main__":
    unittest.main()
