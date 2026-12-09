"""Option-combination matrix of the steps composers (rows A1, E1, C2, C3, H6, H7, E3), gate side: every topology x readout x
design-field combination of `freeing_data/st_gate_matrix.json` (1080 cases). The `base` column is the verdict of the gate at
the base commit 4c43af5, recorded once; `after` is the verdict now. Expected outcomes are written from the rules of the
brief (`freed` below) and compared; the data file is never regenerated to make a test pass.

Each test names the production change that would fail it. Standard library plus the repository's gate; no engine.
"""
import itertools
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from scripts.ci import policy_source as ps  # noqa: E402

DATA = json.loads((HERE / "freeing_data" / "st_gate_matrix.json").read_text())["rows"]
# freeing:integration begin -- on the integrated tree the other rows free more of the same combinations: the ones whose verdict differs
# from the steps rows' own `after` are listed with the row that frees each (every other combination must keep the recorded verdict)
INTEGRATED = {(t, m, tuple(map(tuple, d))): (n, row) for t, m, d, _b, _a, n, row in
              json.loads((HERE / "freeing_data" / "st_gate_matrix_integrated.json").read_text())["rows"]}
# freeing:integration end

BASE=("import ForShor.ShorVerification.Framework.ToomCookTable\nimport ForShor.ShorVerification.Framework.Policy\n"
      "import ForShor.ShorVerification.Submission.Decide\n")
FULL="import ForShor.ShorVerification.Framework.FullRunDesign\n"
CAT="(.catalytic ⟨1, 3, by decide, by decide, by decide⟩)"
VAL={"cat":CAT,"rs":".rossSelinger","fb":".fallback","dir":".direct"}
MEAS="def submittedDesign : Shor.SubmissionDesign := { readout := .semiclassical }"
TOPO={"ref":[], "hyb":["hyb"], "b2":["b2"], "uni":["uni"], "drv":["drv"], "b2hyb":["b2","hyb"], "drvhyb":["drv","hyb"], "cma":["cma"], "cmahyb":["cma","hyb"]}
LINES={"hyb":"def submittedComparator : Shor.ComparatorChoice := .hrsPPHybrid",
 "b2":"def submittedPrimitive : Shor.PrimitiveSynthesis := .catalyticB2",
 "uni":"def submittedPhaseLeaf : Shor.PhaseLeaf := .uniform",
 "cma":"def submittedPhaseLeaf : Shor.PhaseLeaf := .cma ⟨25, 5, by decide, by decide, by decide⟩",
 "drv":"def submittedAqftDriver : Shor.AqftDriver := { work := .directCT 85 }"}
IMP={"hyb":"import ForShor.ShorVerification.Framework.ComparatorChoice\n",
 "b2":"import ForShor.ShorVerification.Framework.PrimitiveSynthesis\n",
 "uni":"import ForShor.ShorVerification.Framework.PhaseLeaf\n",
 "cma":"import ForShor.ShorVerification.Framework.PhaseLeaf\n",
 "drv":"import ForShor.ShorVerification.Framework.AqftDriver\n"}
def build(topo, measured, fields):
    parts=TOPO[topo]
    head=BASE+"".join(IMP[p] for p in parts)+(FULL if fields else "")
    body=(MEAS+"\n" if measured else "")+"".join(LINES[p]+"\n" for p in parts)
    if fields: body+="def submittedFullRunDesign : Shor.FullRunDesign :=\n  { "+", ".join(fields)+" }\n"
    return f"{head}namespace PolicySubmission\n{body}def points := #[1, 2, 3]\nend PolicySubmission\n"
STEPS=("step1","step2","step4","step5")
def designs():
    yield ()
    for s in STEPS:
        for k in ("cat","rs","fb"): yield ((s,k),)
    for s,t in itertools.permutations(STEPS,2):
        for k1,k2 in (("cat","fb"),("cat","rs"),("cat","cat"),("rs","fb")):
            if s<t or k1!=k2: yield ((s,k1),(t,k2))
    yield (("step1","cat"),("step2","cat"),("step5","cat"))
    yield (("synthesis","fb"),)
    yield (("synthesis","fb"),("step2","cat"))
    yield (("synthesis","fb"),("step2","rs"))
    yield (("synthesis","fb"),("step2","cat"),("step5","rs"))
def fields(design): return [f"{f} := some {VAL[k]}" if f.startswith("step") or True else "" for f,k in design]


def freed(topo, measured, design):
    """Shapes the rows free (written from the brief): accepted after, refused before."""
    d=dict(design); parts=set(TOPO[topo]); cats=[f for f,v in d.items() if v=="cat"]
    if not measured or not design: return False
    rs=[f for f,v in d.items() if v=="rs" and f.startswith("step")]
    meths=[f for f,v in d.items() if v in("fb","dir")]
    if "drv" in parts and "hyb" in parts: return bool(cats) and "step4" not in cats and "step4" not in meths      # C2 on the hybrid: the driver is its cuts
    if "hyb" in parts and "step4" in meths: return False
    if "cma" in parts: return False      # a printing leaf keeps the step-plus-method refusal (the leaf overlay refuses the pair)
    if "drv" in parts: return bool(cats) and not meths                        # C2
    if "hyb" in parts and "b2" not in parts and "uni" not in parts:
        if "step4" in cats: return False
        return bool(cats)                                                     # A1 (+E1 beside methods on 1,2,5)
    if parts & {"b2","uni"}:
        if "hyb" in parts and cats: return False
        if "hyb" in parts and "step4" in rs: return bool(cats and meths) and False
        return bool(rs) or bool(cats and meths)                               # H6 / E1 beside B2
    return bool(cats and meths)                                               # E1 on the reference


def verdict(source):
    try:
        ps.validate(source)
    except ValueError:
        return "refuse"
    return "accept"


class GateMatrix(unittest.TestCase):
    def test_the_recorded_after_column_is_the_gate_now(self):
        """Fails if any branch of the A1/E1/C2/H6 hunks of `check_full_run_selector` / `_design_beside_leaf_guard` moves a
        verdict on any of the 1080 combinations."""
        self.assertEqual(len(DATA), 1080)
        for topo, measured, design, _base, after in DATA:
            design = tuple((f, k) for f, k in design)
            with self.subTest(topo=topo, measured=measured, design=design):
                after = INTEGRATED.get((topo, measured, design), (after, None))[0]      # freeing:integration
                self.assertEqual(verdict(build(topo, measured, fields(design))), after)

    def test_only_the_freed_shapes_flip_and_nothing_accepted_is_refused(self):
        """Fails if a hunk admits a combination outside the rows (dispatch only on shapes refused today), or refuses one that
        was admitted."""
        flips = [r for r in DATA if r[3] == "refuse" and r[4] == "accept"]
        self.assertGreater(len(flips), 150)
        for topo, measured, design, base, after in DATA:
            design = tuple((f, k) for f, k in design)
            with self.subTest(topo=topo, measured=measured, design=design):
                if base == "accept":
                    self.assertEqual(after, "accept")
                elif after == "accept":
                    self.assertTrue(freed(topo, measured, design))
                else:
                    self.assertFalse(freed(topo, measured, design))

    def test_coherent_readout_flips_nothing(self):
        """The coherent reference run keeps every refusal of the base gate. Fails if a hunk lifts a refusal without the
        measured-readout condition."""
        for topo, measured, design, base, after in DATA:
            if not measured:
                self.assertEqual(base, after, (topo, design))

    def test_negative_control_a_mutated_predicate_is_caught(self):
        """The freed-set predicate is not vacuous: calling every catalytic step beside the hybrid free (Step 4 included)
        would contradict the recorded refusal of Step 4."""
        bad = [r for r in DATA if r[0] == "hyb" and r[1] and dict(map(tuple, r[2])).get("step4") == "cat" and r[4] == "refuse"]
        self.assertTrue(bad)
        self.assertFalse(any(freed("hyb", True, tuple(map(tuple, r[2]))) for r in bad))


if __name__ == "__main__":
    unittest.main()
