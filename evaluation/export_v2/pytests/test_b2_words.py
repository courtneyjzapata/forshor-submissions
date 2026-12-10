"""The catalyst preparation words of catalyticB2 on the hosted checker: a pinned table, re-certified in the job.

`b2_preparation.run_driver` runs the frozen `b2_prep_driver.py` against the vendored root `data/b2_preparation`: the exact-ring
certifier and a `synth/rs.py` that returns the recorded Ross-Selinger word of `words-v1.json` for (turn, tolerance). The driver's
own certificate runs on every word. These tests check the table (pin, coverage of every (delta, b) the board can ask for, every
word certifying), that the driver's output equals the recorded output of the certified synthesiser for the template policy at
all four deltas, that a changed word or a key outside the table is refused, and that no synthesiser package is imported.

    PYTHONPATH=. python -m pytest export_v2/pytests/test_b2_words.py -q          (from evaluation/)
"""
from __future__ import annotations

import ast
import gzip
import hashlib
import json
import os
import shutil
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
EVAL = HERE.parents[1]
for p in (EVAL, HERE):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
from export_v2 import b2_preparation as bp  # noqa: E402
from export_v2 import mapping  # noqa: E402

ROOT = bp.VENDORED_ROOT
TABLE = ROOT / "words-v1.json"
PIN = json.loads((ROOT / "pin.json").read_text())
TEMPLATE_BYTES = gzip.decompress((HERE / "data" / "b2_preparation_template.json.gz").read_bytes())
TEMPLATE = json.loads(TEMPLATE_BYTES)
C1_CASES = {k: {"b": v["b"], "budget": v["budget"]} for k, v in TEMPLATE["cases"].items()}


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def copy_root(tmp_path: Path) -> Path:
    dest = tmp_path / "root"
    shutil.copytree(ROOT, dest, ignore=shutil.ignore_patterns("__pycache__"))
    return dest


def use_root(monkeypatch, root: Path, *, vendored: bool) -> None:
    monkeypatch.setattr(bp, "SYNTHBACK_ROOT", root)
    if vendored:
        monkeypatch.setattr(bp, "VENDORED_ROOT", root)


# ------------------------------------------------------------------------------------------------ the pins
def test_the_table_is_the_pinned_file():
    """Fails if `words-v1.json` changes without `pin.json` and `b2_preparation.TABLE_SHA256` (an epoch-level change)."""
    assert sha(TABLE) == bp.TABLE_SHA256 == PIN["fileSha256"] == "f536190c2138b4c6b8f10931adb20cb21e3005110b49c6d2f484700348a23e23"


def test_the_vendored_files_are_the_pinned_ones():
    """Each vendored file equals its pinned sha256; the four exact-ring files are the origin file behind the one provenance line."""
    line = (PIN["provenanceLine"] + "\n").encode()
    for rel, meta in PIN["vendored"].items():
        data = (ROOT / rel).read_bytes()
        assert hashlib.sha256(data).hexdigest() == meta["sha256"], rel
        if "originSha256" in meta:
            assert hashlib.sha256(data[len(line):]).hexdigest() == meta["originSha256"] and data.startswith(line), rel
    on_disk = {p.relative_to(ROOT).as_posix() for p in (ROOT / "src").rglob("*.py")}
    assert on_disk == set(PIN["vendored"]), "the vendored set is exactly the pinned one"


def test_the_driver_is_the_frozen_one():
    """The recorded output names the driver that made it; `bind` refuses any other."""
    assert hashlib.sha256(bp.DRIVER.read_bytes()).hexdigest() == TEMPLATE["provenance"]["driverSha256"]


# ------------------------------------------------------------------------------------------------ coverage
def test_every_delta_and_width_the_board_can_ask_for_is_recorded():
    """`primitive_overlay.uniform_b` searches b = 4..64 at the four deltas with budget delta/4; the table holds one word per
    resolution k = 4..b for each, and each budget is the engine's own (delta x 1/2 / 2)."""
    doc = json.loads(TABLE.read_text())
    assert sorted(doc["budgets"]) == sorted(mapping.DELTA_VALUES) == sorted(doc["words"])
    for delta, value in mapping.DELTA_VALUES.items():
        assert Fraction(doc["budgets"][delta]) == Fraction(str(value)) / 4
        assert sorted(map(int, doc["words"][delta])) == list(range(4, 65))
        for b, words in doc["words"][delta].items():
            assert len(words) == int(b) - 3 and all(isinstance(w, str) for w in words)
    assert PIN["cases"] == 244 and PIN["words"] == 7564 == sum(len(w) for d in doc["words"].values() for w in d.values())


def test_every_recorded_word_certifies_from_the_exact_ring():
    """All 7,564 words, by the driver's own certificate (projective operator norm at budget / (b - 3)); this is the check the
    hosted run repeats for the words of the submission's own four cases."""
    sys.path.insert(0, str(ROOT / "src"))
    try:
        from synthback.exact.certify import certify
        from synthback.exact.words import word_to_matrix
        doc = json.loads(TABLE.read_text())
        n = 0
        for delta, budget in doc["budgets"].items():
            for b, words in doc["words"][delta].items():
                tol = Fraction(budget) / (int(b) - 3)
                for k, word in zip(range(4, int(b) + 1), words):
                    assert certify(word_to_matrix(word, "chronological"), Fraction((1 << k) - 1, 1 << k), tol, "op_projective"), (delta, b, k)
                    n += 1
        assert n == 7564
    finally:
        sys.path.remove(str(ROOT / "src"))
        for name in [m for m in sys.modules if m == "synthback" or m.startswith("synthback.")]:
            del sys.modules[name]


# ------------------------------------------------------------------------------------------------ same output as the synthesiser's
def test_the_driver_output_equals_the_recorded_synthesiser_output_at_all_four_deltas():
    """The template policy's request (b = 28, 33, 34, 41) through the vendored root gives the recorded output of the certified
    synthesiser, whole document (words, T, tolerances, driver hash). Fails if a recorded word differs from what it returned."""
    result = bp.run_cases(C1_CASES)
    assert sorted(result["cases"]) == sorted(mapping.DELTA_VALUES)
    assert json.dumps(result, sort_keys=True) + "\n" == TEMPLATE_BYTES.decode() + "\n"
    assert [result["cases"][d]["b"] for d in ("1e-2", "3e-4", "1e-4", "1e-6")] == [28, 33, 34, 41]


def test_no_environment_variable_is_needed():
    """With both variables unset the vendored root and this interpreter are the defaults; the variables still override."""
    probe = ("import sys; sys.path.insert(0, %r); from export_v2 import b2_preparation as b; "
             "print(b.SYNTHBACK_PYTHON == __import__('pathlib').Path(sys.executable), b.SYNTHBACK_ROOT == b.VENDORED_ROOT, "
             "b.SYNTHBACK_PYTHON, b.SYNTHBACK_ROOT)") % str(EVAL)
    clean = {k: v for k, v in os.environ.items() if not k.startswith("FORSHOR_SYNTHBACK")}
    out = subprocess.run([sys.executable, "-c", probe], env=clean, capture_output=True, text=True, check=True).stdout.split()
    assert out[:2] == ["True", "True"]
    over = subprocess.run([sys.executable, "-c", probe], env={**clean, "FORSHOR_SYNTHBACK_PYTHON": "/p/python", "FORSHOR_SYNTHBACK_ROOT": "/r"},
                          capture_output=True, text=True, check=True).stdout.split()
    assert over == ["False", "False", "/p/python", "/r"]


def test_a_word_source_that_is_not_there_keeps_its_refusal_class(monkeypatch):
    monkeypatch.setattr(bp, "SYNTHBACK_ROOT", Path("/nonexistent-root"))
    with pytest.raises(bp.PreparationRefused) as caught:
        bp.run_cases(C1_CASES)
    assert caught.value.cls == "R:b2-preparation-unpriced"


# ------------------------------------------------------------------------------------------------ refusals
def test_a_changed_table_is_not_the_pinned_one(monkeypatch, tmp_path):
    """The vendored table is read only if it is the pinned file."""
    root = copy_root(tmp_path)
    doc = json.loads((root / "words-v1.json").read_text())
    doc["words"]["1e-2"]["28"][-1] += "T"
    (root / "words-v1.json").write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n")
    use_root(monkeypatch, root, vendored=True)
    with pytest.raises(bp.PreparationRefused, match="not the pinned table"):
        bp.run_cases(C1_CASES)


def test_a_tampered_word_is_refused_in_the_job(monkeypatch, tmp_path):
    """Even with the table pin out of the way, the driver's own certificate refuses a word that is not within tolerance."""
    root = copy_root(tmp_path)
    doc = json.loads((root / "words-v1.json").read_text())
    doc["words"]["1e-2"]["28"][11] = "TTT"          # k = 15
    (root / "words-v1.json").write_text(json.dumps(doc, sort_keys=True, separators=(",", ":")) + "\n")
    use_root(monkeypatch, root, vendored=False)
    with pytest.raises(bp.PreparationRefused, match="R:b2-preparation") as caught:
        bp.run_cases(C1_CASES)
    assert "the preparation word for 32767/32768 does not certify within 1/10000" in str(caught.value)


@pytest.mark.parametrize("case", [{"b": 65, "budget": "1/400"}, {"b": 28, "budget": "1/399"}, {"b": 28, "budget": "1/401"}])
def test_a_key_outside_the_table_is_refused_by_name(case):
    """A width above 64 or a budget that is not delta/4 asks for a (turn, tolerance) the table does not hold."""
    with pytest.raises(bp.PreparationRefused, match="R:b2-preparation") as caught:
        bp.run_cases({"1e-2": case})
    assert "no recorded word for turn 15/16 at tolerance" in str(caught.value)


# ------------------------------------------------------------------------------------------------ no synthesiser package
BANNED = {"pygridsynth", "numba", "llvmlite", "cvxpy", "scipy", "matplotlib", "numpy"}


def test_the_vendored_files_do_not_import_a_synthesiser_package():
    for path in (ROOT / "src").rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text())):
            names = ([a.name for a in node.names] if isinstance(node, ast.Import)
                     else [node.module or ""] if isinstance(node, ast.ImportFrom) and not node.level else [])
            assert not {n.split(".")[0] for n in names} & BANNED, path
    # and at run time: the driver's own imports bring in none of them
    probe = ("import sys; sys.path.insert(0, %r); from synthback.synth.rs import rs_word; from fractions import Fraction as F; "
             "rs_word(F(15, 16), F(1, 10000)); bad = sorted(m for m in sys.modules if m.split('.')[0] in %r); print(bad)"
             % (str(ROOT / "src"), tuple(BANNED)))
    out = subprocess.run([sys.executable, "-B", "-c", probe], capture_output=True, text=True)
    assert out.returncode == 0 and out.stdout.strip() == "[]", out.stderr[-300:]


# ------------------------------------------------------------------------------------------------ the policy route (engine)
@pytest.mark.slow
def test_run_driver_makes_the_template_policys_words_and_they_bind():
    """From the policy itself (the engine's own b and budget at each delta): the output equals the recorded one and binds."""
    import _hybrid_support as S
    P = S.template_policy()
    result = bp.run_driver(P)
    assert json.dumps(result, sort_keys=True) + "\n" == TEMPLATE_BYTES.decode() + "\n"
    assert sorted(bp.bind(result, P)) == sorted(mapping.DELTA_VALUES)


@pytest.mark.slow
def test_the_engine_never_asks_for_a_width_or_budget_outside_the_table():
    """`uniform_b` over a wide range of site counts at every delta stays inside b = 4..64 with budget delta/4 (beyond that range it
    refuses itself: no width within 64 bits)."""
    from export_v2 import primitive_overlay as po
    doc = json.loads(TABLE.read_text())
    for delta, value in mapping.DELTA_VALUES.items():
        for sites in (1, 10, 10**3, 10**6, 10**9, 10**12):
            b, budget = po.uniform_b(sites, Fraction(str(value)))
            assert budget == Fraction(doc["budgets"][delta]) and str(b) in doc["words"][delta]
