"""Real Lean prints through the integration pin (ForShor ef6ae76), one per option, read by the producer's own readers.

Each document is what ForShor's executable printed for the file beside it, built by the verifier route (`intake_v2.policy_from_lean`: the
lexical gate, `lake build`, `lake exe`, then this reader) in a built ForShor tree at ef6ae76 with the sketch-first kit's `lake` (one Lean
build at a time). The files: `integration_print_<option>_ef6ae76.json.gz` (the printed document) and `...submitted.lean.gz` (the submitted file).
  f4     a k = 2 PhaseTripleProduct table on the points 0, infinity, 1, 3 (3 is not a signed power of two): kernel-checked by ForShor, with its
         `board_check`; the reader takes it down the general-kernel point rule
  kick   the measured-readout fixture with `step4 := some (.selectiveKick { maxGradientBits := 32 })` (CANARY_PLAN_h3.md K1)
  shell  the coherent reference fixture with `submittedPhaseLeaf := .signedProduct` (CANARY_PLAN_shell.md SC3)
Fails if a Lean-side print stops being read as the option it declares."""
import gzip
import hashlib
import json
import sys
from pathlib import Path

import pytest

EVALUATION = Path(__file__).resolve().parents[2]
for extra in (EVALUATION.parent, EVALUATION, Path(__file__).parent):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import intake_v2  # noqa: E402
from export_v2 import kick_overlay as K, signed_product_leaf as SP  # noqa: E402
from export_v2 import engine, phase_leaf  # noqa: E402
from policy_options import check_measured_full_run_export  # noqa: E402
from scripts.ci import policy_source  # noqa: E402

DATA = Path(__file__).parent / "data"
PIN = "ef6ae76d97062a3e91202e2aa4d1173ac68892d0"


def printed(option):
    return json.loads(gzip.decompress((DATA / f"integration_print_{option}_ef6ae76.json.gz").read_bytes()))


def source(option):
    return gzip.decompress((DATA / f"integration_print_{option}_ef6ae76.submitted.lean.gz").read_bytes()).decode()


@pytest.mark.parametrize("option", ["f4", "kick", "shell"])
def test_the_submitted_file_passes_the_source_gate(option):
    # Fails if the CI source gate refuses a file the Lean build of the pinned verifier accepted and printed.
    policy_source.validate(source(option))


def test_the_f4_print_is_read_down_the_general_kernel_route():
    # Fails if ForShor's board_check print of a non-dyadic PhaseTripleProduct table is not read as the general-kernel point rule, or its
    # tables differ from the file's points.
    doc = printed("f4")
    assert doc["schema"] == "forshor.ptp-policy-submission/v1" and doc["board_check"]["point_rule"] == "general-kernel"
    assert doc["board_check"]["theorem"] == "PTPPolicySubmission.check" and doc["board_check"]["width"] == 2048
    eng = engine.load()
    P = intake_v2.policy_from_ptp_document(eng, doc)
    assert P.mode == eng.tables.TRIPLE
    intake_v2.require_kernel_checked_points(eng, P, doc)
    assert {"kind": "int", "z": 3} in [pt for band in doc["bands"] for pt in band["points"]]     # the point that is not a signed power of two


def test_the_kick_print_is_read_as_the_kick_the_file_declares():
    # Fails if the print of a Step-4 kick at 32 bits is not read as that kick, or stops passing the measured export gate, the kick's pairing
    # check and the converter (no QFT design).
    doc = printed("kick")
    assert doc["submitted_full_run"] == K.selection_of_kicks({"step4": 32}) and doc["submitted_readout"] == "semiclassical"
    assert K.kicks_of_document(doc) == {"step4": 32}
    check_measured_full_run_export(doc)
    intake_v2.check_kick_beside(doc)
    selection, design = intake_v2.compiled_full_run(doc, measured=True)
    assert design is None and selection == doc["submitted_full_run"]
    assert "maxGradientBits := 32" in source("kick")


def test_the_shell_print_is_read_as_the_signed_product_leaf_the_file_declares():
    # Fails if the print of `.signedProduct` is not read as that leaf, or the binding between the file and the export is not exact.
    doc = printed("shell")
    assert doc[phase_leaf.LEAF_KEY] == {"schema": phase_leaf.SCHEMA, "form": SP.FORM}
    leaf = intake_v2.compiled_leaf(doc)
    assert leaf.form == SP.FORM
    declared = policy_source.check_leaf_selector(source("shell"))
    assert declared == {"form": SP.FORM}
    assert intake_v2.check_leaf_binding(doc, declared).form == SP.FORM
    with pytest.raises(intake_v2.Refused):
        intake_v2.check_leaf_binding({k: v for k, v in doc.items() if k != phase_leaf.LEAF_KEY}, declared)
