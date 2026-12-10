"""The PhaseTripleProduct general-point path (`export_v2/point_rule.py`, the `PTP_*` names): a PhaseTripleProduct policy
with a point other than 0, infinity, a signed power of two or its reciprocal is admitted on ForShor's kernel check of the
submission's own build (`PTPPolicySubmission.check`, `chain_exact`, and `lean_lib PTPPolicyBoardLadder`'s `board_ladder`)
with the Python cross-check beside it; a policy on dyadic points keeps STO's PhaseTripleProduct mirror and its evidence.

WHAT IS REAL: the contract twin, the exact ladder, the threshold rule, the evidence records and their checks, the intake's
general branch, and the engine's price. STOOD IN FOR: ForShor's build and its printed document (a dict in the shape ForShor
prints), `lake build PTPPolicyBoardLadder`, and the STO harness. Every test names the production change that would fail it."""
from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import sys
from pathlib import Path

import pytest

EVALUATION = Path(__file__).resolve().parents[2]
ROOT = EVALUATION.parent
for extra in (EVALUATION, Path(__file__).parent):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

from export_v2 import canon, evidence, point_rule as pr  # noqa: E402
import ptp_general_support as S  # noqa: E402
from test_point_rule import MODEL, PIN, make_tree, pinned, REFUSE_STUB  # noqa: E402,F401  (pinned: fixture)
from test_hybrid_publication import ctx  # noqa: E402,F401  (fixture)
from test_primitive_gate import template  # noqa: E402,F401  (fixture)

REF = json.loads((ROOT / "policies" / "ref_ptp_2048.json").read_text())
ND = S.nondyadic_policy(REF)
RECORDED_PRICE = (109496881, 6816)     # (T, qubits) of ND on the PhaseTripleProduct board at delta 1e-2, as the engine prices it
LADDER = [{"width": 2048, "k": 6}, {"width": 375, "k": 3}, {"width": 130, "k": 2}, {"width": 68, "k": None}]


def archived_ptp_records():
    for path in sorted((EVALUATION / "export_v2" / "evidence-archive").glob("*/*.record.json")):
        pol = json.loads(path.with_name(path.name.replace(".record.", ".policy.")).read_text())
        if pol["mode"] == "PhaseTripleProduct":
            yield path.name, json.loads(path.read_text()), pol


def ptp_kernel_of(policy, pin=PIN):
    """The kernel record the intake assembles once ForShor's build has passed and `lean_lib PTPPolicyBoardLadder` has built."""
    ladder = pr.check_policy(policy, 2048)["exact_ladder"]
    kernel = pr.kernel_block(ptp_board_check(), pin, pr.TRIPLE, ladder)
    kernel["theorems"] = list(pr.PTP_KERNEL_THEOREMS)
    kernel["ladderModuleSha256"] = hashlib.sha256(pr.ladder_module(kernel["exactLadder"], pr.TRIPLE).encode()).hexdigest()
    return kernel


def ptp_board_check():
    return {"point_rule": "general-kernel", "theorem": "PTPPolicySubmission.check",
            "statement": "PTPPolicySubmission.policy.check = true", "checks": "...", "width": 2048}


def ptp_printed_of(policy, with_board_check=True):
    def op(o):
        o = pr.op_of(o)
        if o[0] == "addScaled":
            return {"op": "addScaled", "dst": o[1], "src": o[2], "negSrc": o[3], "shift": o[4]}
        return {"op": o[0], "i": o[1], **({"n": o[2]} if len(o) > 2 else {})}
    pts = lambda b: [{"kind": "int", "z": v} if k == "int" else {"kind": "frac", "m": v} for k, v in map(pr.point_of, b["point_order"])]
    doc = {"schema": "forshor.ptp-policy-submission/v1",
           "bands": [{"threshold": b["threshold"], "k": b["k"], "points": pts(b), "ops": [op(o) for o in b["operations"]]} for b in policy["bands"]]}
    if with_board_check:
        doc["board_check"] = ptp_board_check()
    return doc


# ---------------------------------------------------------------- the rule and the twin on PhaseTripleProduct tables

def test_the_synthetic_tables_are_what_the_tests_say():
    # Fails if the generator stops producing non-dyadic PhaseTripleProduct tables (or the reference's widest band changes).
    assert pr.policy_rule(ND) == pr.GENERAL
    assert [g["pointRule"] for g in pr.point_gate(ND["bands"])] == [pr.DYADIC, pr.GENERAL, pr.GENERAL]
    assert pr.non_dyadic_points(ND["bands"]) == ["band 1, point 5 = 3", "band 1, point 6 = -3", "band 2, point 3 = 3"]
    assert [len(b["point_order"]) for b in ND["bands"]] == [pr.point_count(pr.TRIPLE, b["k"]) for b in ND["bands"]] == [16, 7, 4]


def test_every_recorded_phase_triple_product_policy_is_dyadic_and_passes_the_twin():
    # Fails if a PhaseTripleProduct policy the boards already admit leaves the STO mirror's path, or if the twin of STO's contract
    # (three-sided: `3k - 2` points) refuses a table the Lean mirror accepted.
    seen = 0
    for name, rec, pol in archived_ptp_records():
        assert pr.policy_rule(pol) == pr.DYADIC and not evidence._general_rule(pol), name
        if rec.get("verdict") == "accepted":
            seen += 1
            assert all(not pr.table_problems(pol["mode"], b["k"], b["point_order"], b["operations"]) for b in pol["bands"]), name
    assert seen >= 8
    assert pr.policy_rule(REF) == pr.DYADIC


def test_the_exact_ladder_agrees_with_the_phase_triple_product_oracle_and_every_recorded_ladder():
    # The PhaseProduct exact-width transcription (`pr.exact_ladder`) is the PhaseTripleProduct one: ForShor's `tight_le_iff_of_run`
    # reads the arity and the program alone. Fails if the two Python transcriptions part (on the recorded policies, whose ladders
    # the Lean mirror's certificate re-proved, or on a non-dyadic one).
    spec = importlib.util.spec_from_file_location("_ptp_exact_width_for_test", ROOT / "scripts" / "ptp_exact_width.py")
    oracle = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(oracle)
    n = 0
    for name, rec, pol in archived_ptp_records():
        if rec.get("verdict") != "accepted":
            continue
        ours = pr.exact_ladder(pol, 2048)
        assert [[r["width"], r["k"]] for r in ours] == [list(r) for r in rec["python_exact_ladder"]], name
        assert [[r["width"], r["k"]] for r in ours] == [list(r) for r in oracle.exact_ladder(_site(pol), 2048)], name
        n += 1
    assert n >= 8
    assert pr.exact_ladder(ND, 2048) == LADDER
    assert [[r["width"], r["k"]] for r in pr.exact_ladder(ND, 2048)] == [list(r) for r in oracle.exact_ladder(_site(ND), 2048)]


def _site(pol):
    return {"bands": [{"threshold": b["threshold"], "k": b["k"], "operations": b["operations"]} for b in pol["bands"]]}


# ---------------------------------------------------------------- the cross-check

def test_the_non_dyadic_policy_is_admitted_and_the_check_is_a_pure_function():
    # Fails if a table the kernel admits (3k - 2 distinct points, ordered consumption, return to start) is refused for its
    # points, or if the record stops being re-derivable by a publisher.
    rec = pr.check_policy(ND, 2048)
    assert rec["verdict"] == "accepted" and rec["pointRule"] == pr.GENERAL and rec["mode"] == "PhaseTripleProduct"
    assert rec["exact_ladder"] == LADDER
    assert pr.check_policy(ND, 2048) == rec


@pytest.mark.parametrize("mutate,stage,phrase", [
    (lambda p: p["bands"][1]["point_order"].__setitem__(6, "3"), "check", "points not distinct after normalization: 3"),
    (lambda p: p["bands"][1]["point_order"].pop(), "check", "point count: 6 points, PhaseTripleProduct k = 3 needs 7"),
    (lambda p: p["bands"][1]["point_order"].__setitem__(slice(5, 7), ["-3", "3"]), "check", "consumption: phaseProduct"),
    (lambda p: p["bands"][2]["operations"].append(["shiftL", 0, 1]), "check", "return: the program does not return"),
    (lambda p: p["bands"][2]["operations"].insert(0, ["addScaled", 1, 1, 1, 0]), "check", "safety: addScaled with dst = src"),
    (lambda p: p["bands"].reverse(), "check", "thresholds not strictly decreasing"),
    (lambda p: p["bands"][2].__setitem__("threshold", 3), "threshold", "threshold too low: band 2"),
])
def test_a_broken_non_dyadic_ptp_policy_is_refused_in_the_mirrors_words(mutate, stage, phrase):
    # Fails if the general path admits a table STO's contract (without its point clause) or the threshold rule refuses, or
    # refuses it in other words than the STO mirror's stages.
    bad = copy.deepcopy(ND)
    mutate(bad)
    rec = pr.check_policy(bad, 2048)
    assert rec["verdict"] == "rejected" and rec["rejection"]["stage"] == stage, rec.get("rejection")
    assert phrase in rec["rejection"]["reason"] + rec["rejection"]["detail"]


def test_the_general_path_never_takes_a_dyadic_ptp_policy_and_names_the_ptp_mirror():
    # Fails if a dyadic PhaseTripleProduct policy is moved off STO's mirror, or the refusal names the PhaseProduct harness.
    rec = pr.check_policy(REF, 2048)
    assert rec["rejection"]["stage"] == "points" and "check_ptp_policy" in rec["rejection"]["reason"]
    assert "check_banded_policy" in pr.check_policy(json.loads((ROOT / "policies" / "ref_pp_2048.json").read_text()), 2048)["rejection"]["reason"]
    assert pr.check_policy({**ND, "mode": "Other"}, 2048)["rejection"]["stage"] == "parse"


def test_a_phase_product_policy_with_phase_triple_product_arity_is_refused_by_its_point_count():
    # The mode decides the point count (2k - 1 against 3k - 2): fails if a PhaseProduct table is admitted as PhaseTripleProduct.
    pp = copy.deepcopy(ND); pp["mode"] = "PhaseProduct"
    assert pr.check_policy(pp, 2048)["rejection"]["stage"] == "check"
    assert "needs" in pr.check_policy(pp, 2048)["rejection"]["detail"]


def test_the_tree_routes_gate_no_longer_refuses_a_triple_table_for_its_points():
    # `admit_tables` is the gate of the route that runs ForShor's kernel without a mirror: fails if it adds a point-clause
    # problem to a PhaseTripleProduct table (the PhaseTripleProduct contract has none).
    got = pr.admit_tables([{"threshold": b["threshold"], "k": b["k"], "points": b["point_order"], "ops": b["operations"]}
                           for b in ND["bands"]], pr.TRIPLE)
    assert got["admissible"] and got["pointRule"] == pr.GENERAL


# ---------------------------------------------------------------- the kernel record and the evidence

def test_the_ptp_kernel_block_is_read_strictly_from_forshors_document():
    # Fails if the document's `board_check` is read more loosely than ForShor prints it (no ladder: the build of the
    # ladder module is the kernel's statement of it), or if a PhaseProduct block is taken for a PhaseTripleProduct one.
    got = pr.kernel_block(ptp_board_check(), PIN, pr.TRIPLE, LADDER)
    assert got["theorems"] == ["PTPPolicySubmission.check"] and got["statement"] == pr.PTP_CHECK_STATEMENT and got["exactLadder"] == LADDER
    for bad in (None, {}, {**ptp_board_check(), "extra": 1}, {**ptp_board_check(), "theorem": "PolicySubmission.board_check"},
                {**ptp_board_check(), "width": 1024}, {**ptp_board_check(), "exact_ladder": LADDER},
                {**ptp_board_check(), "statement": "Shor.Board.obligation PolicySubmission.policy.policy = true"}):
        with pytest.raises(pr.PointRuleError):
            pr.kernel_block(bad, PIN, pr.TRIPLE, LADDER)
    with pytest.raises(pr.PointRuleError):
        pr.kernel_block(ptp_board_check(), PIN, "Other", LADDER)
    with pytest.raises(pr.PointRuleError):               # a PhaseProduct block names its own theorem and carries the ladder
        pr.kernel_block({**ptp_board_check(), "exact_ladder": LADDER}, PIN)
    src = pr.ladder_module(LADDER, pr.TRIPLE)
    assert "import ForShor.ShorVerification.Submission.PTPPolicyCheck" in src and "namespace PTPPolicySubmission" in src
    assert "policy.ladderX _root_.PTPPolicySubmission.target" in src and "decide +kernel" in src
    assert "#assert_axioms _root_.PTPPolicySubmission.board_ladder" in src
    assert "[(2048, some 6), (375, some 3), (130, some 2), (68, none)]" in src
    assert src != pr.ladder_module(LADDER)               # the PhaseProduct module is untouched by the new argument
    assert pr.ladder_module(LADDER) == pr.ladder_module(LADDER, pr.PAIR) and "namespace PolicySubmission" in pr.ladder_module(LADDER)


def test_the_ptp_kernel_record_becomes_evidence_with_its_proof(tmp_path, pinned):
    # Fails if the evidence of a non-dyadic PhaseTripleProduct policy stops carrying the kernel's three theorems, names
    # the PhaseProduct harness, or is accepted for another board.
    kernel = ptp_kernel_of(ND)
    env = evidence.general_envelope(ND, make_tree(tmp_path), tmp_path / "out", kernel)
    assert env["harness"] == pr.PTP_HARNESS and env["record"]["tool"] == pr.PTP_HARNESS
    assert env["record"]["verdict"] == "accepted" and env["record"]["kernel"] == kernel
    got, why = evidence.stomirror_from_envelope(env, ND, MODEL, "ptp")
    assert why is None
    assert got == {"harness": pr.PTP_HARNESS, "widths": "exact", "verdict": "accepted", "recordSha256": canon.sha256_hex(env["record"]),
                   "claim": pr.PTP_CLAIM, "ran": {"lean": MODEL["lean"], "stoCommit": MODEL["sto"]["commit"],
                                                  "forshorPin": MODEL["forshor"]["pin"]},
                   "pointRule": pr.GENERAL, "kernel": kernel}
    assert got["kernel"]["theorems"] == ["PTPPolicySubmission.check", "PTPPolicySubmission.chain_exact", "PTPPolicySubmission.board_ladder"]
    for board in ("pp", "full"):
        assert evidence.stomirror_from_envelope(env, ND, MODEL, board)[0] is None
    # and a PhaseProduct envelope is no evidence for a PhaseTripleProduct policy
    pp_env = copy.deepcopy(env); pp_env["harness"] = pr.HARNESS
    assert evidence.stomirror_from_envelope(pp_env, ND, MODEL, "ptp")[0] is None


@pytest.mark.parametrize("edit,phrase", [
    (lambda r: r["kernel"].pop("theorems"), "no complete kernel proof"),
    (lambda r: r.pop("kernel"), "no complete kernel proof"),
    (lambda r: r["kernel"].__setitem__("theorems", ["PTPPolicySubmission.check"]), "check, chain_exact and board_ladder"),
    (lambda r: r["kernel"].__setitem__("theorems", ["PolicySubmission.board_check", "PolicySubmission.board_ladder"]), "check, chain_exact and board_ladder"),
    (lambda r: r["kernel"].__setitem__("statement", "Shor.Board.obligation PolicySubmission.policy.policy = true"), "check, chain_exact and board_ladder"),
    (lambda r: r["kernel"].__setitem__("forshorCommit", "4" * 40), "not the pinned verifier"),
    (lambda r: r["kernel"]["exactLadder"][1].__setitem__("width", 374), "ladder module"),
    (lambda r: r["crossCheck"].__setitem__("exact_ladder", []), "cross-check is not the one re-derived"),
    (lambda r: r.__setitem__("tool", pr.HARNESS), "not a general-path record"),
])
def test_a_ptp_record_without_a_matching_kernel_proof_is_refused(tmp_path, pinned, edit, phrase):
    # Fails if a record whose proof is missing, incomplete, from another verifier, from the other board's harness, or
    # inconsistent with its own ladder module is accepted.
    env = evidence.general_envelope(ND, make_tree(tmp_path), tmp_path / "out", ptp_kernel_of(ND))
    forged = copy.deepcopy(env)
    edit(forged["record"])
    got, why = evidence.stomirror_from_envelope(forged, ND, MODEL, "ptp")
    assert got is None and phrase in why, why


def test_a_disagreement_between_the_kernel_and_the_cross_check_is_a_tool_failure_on_ptp_too(tmp_path, pinned):
    # Fails if a cross-check that disagrees with the kernel becomes a pass or a verdict: it is `Unverified`.
    kernel = ptp_kernel_of(ND)
    kernel["exactLadder"] = kernel["exactLadder"][:1] + [{"width": 374, "k": 3}] + kernel["exactLadder"][2:]
    with pytest.raises(evidence.Unverified):
        evidence.general_envelope(ND, make_tree(tmp_path), tmp_path / "out", kernel)
    bad = copy.deepcopy(ND); bad["bands"][1]["point_order"][6] = "3"
    with pytest.raises(evidence.Unverified):
        evidence.general_envelope(bad, make_tree(tmp_path / "b"), tmp_path / "b" / "out", ptp_kernel_of(ND))
    env = evidence.general_envelope(ND, make_tree(tmp_path / "c"), tmp_path / "c" / "out", ptp_kernel_of(ND))
    swapped = copy.deepcopy(env); swapped["policyDigest"] = canon.policy_digest(REF)
    assert "dyadic" in evidence.stomirror_from_envelope(swapped, REF, MODEL, "ptp")[1]


def test_without_the_kernel_a_non_dyadic_ptp_policy_is_refused_and_no_harness_runs(tmp_path, pinned):
    # Fails if a non-dyadic PhaseTripleProduct policy reaches STO's Lean harness (`check_ptp_policy`, which would refuse it at
    # its point clause against the frozen epoch pin) or if a Python-only record is accepted.
    env = evidence.run_mirror(ND, "ptp", make_tree(tmp_path), tmp_path / "out")
    assert env["harness"] == pr.PTP_HARNESS and env["record"]["verdict"] == "rejected"
    assert env["record"]["rejection"]["stage"] == "points" and "PTPPolicySubmission.check" in env["record"]["rejection"]["reason"]
    got, why = evidence.stomirror_from_envelope(env, ND, MODEL, "ptp")
    assert got is None and "did not accept" in why


def test_a_dyadic_ptp_policy_still_runs_the_ptp_harness_and_its_evidence_is_unchanged(tmp_path):
    # Fails if the gate changes anything for a dyadic PhaseTripleProduct policy: the harness runs and the evidence has the six
    # keys it always had (no pointRule).
    stub = ("import hashlib, json, sys\nfrom pathlib import Path\nargs = sys.argv[1:]\npolicy = Path(args[0]); out = Path(args[args.index('--out') + 1])\n"
            "doc = json.loads(policy.read_text())\n"
            "out.write_text(json.dumps({'tool': 'stub', 'policy_sha256': hashlib.sha256(policy.read_bytes()).hexdigest(), 'target_width': 2048,"
            " 'widths': 'exact', 'mode': doc['mode'], 'verdict': 'accepted', 'bands': [{'threshold': b['threshold'], 'k': b['k']} for b in doc['bands']]}))\n")
    env = evidence.run_mirror(REF, "ptp", make_tree(tmp_path, stub), tmp_path / "out")
    assert env["harness"] == "check_ptp_policy" and env["record"]["tool"] == "stub"
    got, why = evidence.stomirror_from_envelope(env, REF, MODEL, "ptp")
    assert why is None and set(got) == {"harness", "widths", "verdict", "recordSha256", "claim", "ran"}


# ---------------------------------------------------------------- intake: the kernel check is required

def test_intake_requires_forshors_ptp_document_for_non_dyadic_points():
    # Fails if a non-dyadic PhaseTripleProduct policy is admitted without ForShor's printed document of exactly its bands, or
    # with the other board's document, or if a dyadic one is asked for anything new.
    import intake_v2
    from export_v2 import engine
    eng = engine.load()
    assert intake_v2.general_points_planned(ND, None, None).startswith("band 1, point 5 = 3")
    assert "submit the Lean file" in intake_v2.general_points_planned(ND, None, Path("forshor"))     # no template to build one from
    assert intake_v2.general_points_planned(ND, ptp_printed_of(ND), None) is None
    assert intake_v2.general_points_planned(REF, None, None) is None
    P = eng.tables.Policy.from_json(ND)
    intake_v2.require_kernel_checked_points(eng, P, ptp_printed_of(ND))
    other = copy.deepcopy(ND); other["bands"] = other["bands"][:2]
    pp_doc = {**ptp_printed_of(ND), "schema": "forshor.policy-submission/v1"}
    for printed in (None, {"schema": "forshor.ptp-policy-submission/v1", "bands": []}, ptp_printed_of(other), pp_doc):
        with pytest.raises(intake_v2.Refused) as caught:
            intake_v2.require_kernel_checked_points(eng, P, printed)
        assert caught.value.stage == "points"
    got = copy.deepcopy(ND); got["bands"][2]["point_order"][3] = "5"      # the printed bands are the submitted bands, point by point
    with pytest.raises(intake_v2.Refused):
        intake_v2.require_kernel_checked_points(eng, P, ptp_printed_of(got))


def test_intake_admits_a_non_dyadic_ptp_policy_only_on_forshors_kernel(tmp_path, monkeypatch, pinned):
    # The intake's general path with git and lake answered here. Fails if it admits the policy without ForShor's `board_check`
    # from the pinned verifier and a built `PTPPolicyBoardLadder`, builds the PhaseProduct ladder module instead, or turns a
    # disagreement into anything but `Incomplete("unverified")`.
    import intake_v2
    state = {"head": PIN, "dirty": "", "rc": 0, "log": ""}
    calls = []

    def check_output(cmd, cwd=None, text=None, **kw):
        return state["head"] + "\n" if cmd[1] == "rev-parse" else state["dirty"]

    def run(cmd, *, cwd=None, timeout=None, pass_fds=(), stdout_path=None, merge_stderr=False, **kw):
        calls.append(list(cmd))
        Path(stdout_path).write_text(state["log"])
        return {"returncode": state["rc"], "outcome": None, "reason": None, "signal": None, "stdout": "", "stderr": ""}

    monkeypatch.setattr(intake_v2.subprocess, "check_output", check_output)
    monkeypatch.setattr(intake_v2.guard, "run", run)
    printed = ptp_printed_of(ND)

    def attempt(name, doc=printed):
        work = tmp_path / name
        (work / "forshor-tree" / "ForShor" / "ShorVerification" / "Submission").mkdir(parents=True)
        return intake_v2.general_kernel_envelope(ND, doc, tmp_path / "forshor", work, make_tree(work)), work

    env, work = attempt("ok")
    assert calls == [["lake", "build", "PTPPolicyBoardLadder"]]
    sub = work / "forshor-tree" / "ForShor" / "ShorVerification" / "Submission"
    assert (sub / "PTPPolicyBoardLadder.lean").read_text() == pr.ladder_module(LADDER, pr.TRIPLE)
    assert not (sub / "PolicyBoardLadder.lean").exists()
    got, why = evidence.stomirror_from_envelope(env, ND, MODEL, "ptp")
    assert why is None and got["kernel"]["theorems"] == list(pr.PTP_KERNEL_THEOREMS) and got["kernel"]["exactLadder"] == LADDER
    from export_v2 import engine
    eng = engine.load()
    intake_v2.require_general_kernel(eng, eng.tables.Policy.from_json(ND), printed, got["kernel"])

    without = {k: v for k, v in printed.items() if k != "board_check"}
    with pytest.raises(intake_v2.Refused) as caught:
        attempt("missing", without)
    assert caught.value.stage == "points" and "no board_check" in caught.value.reason
    with pytest.raises(intake_v2.Refused):                              # a PhaseProduct-shaped block (it carries a ladder)
        attempt("pp-shaped", {**printed, "board_check": {**ptp_board_check(), "exact_ladder": LADDER}})
    state["head"] = "4" * 40
    with pytest.raises(intake_v2.Incomplete) as caught:
        attempt("other-pin")
    assert caught.value.stage == "setup" and caught.value.deterministic
    state["head"] = PIN
    state["rc"] = 1
    state["log"] = "error: ./ForShor/ShorVerification/Submission/PTPPolicyBoardLadder.lean:6:1: the ladder does not hold\n"
    with pytest.raises(intake_v2.Incomplete) as caught:
        attempt("ladder-refused")
    assert caught.value.stage == "unverified" and caught.value.deterministic
    state["rc"], state["log"] = 0, ""

    def attempt_bad(policy):
        work = tmp_path / "bad"
        (work / "forshor-tree" / "ForShor" / "ShorVerification" / "Submission").mkdir(parents=True)
        return intake_v2.general_kernel_envelope(policy, printed, tmp_path / "forshor", work, make_tree(work))
    bad = copy.deepcopy(ND); bad["bands"][1]["point_order"][6] = "3"
    with pytest.raises(intake_v2.Incomplete) as caught:                  # the cross-check refuses what the kernel (stood in) admitted
        attempt_bad(bad)
    assert caught.value.stage == "unverified"


# ---------------------------------------------------------------- the price reads no point

@pytest.mark.slow
def test_the_engine_replays_and_prices_a_non_dyadic_ptp_policy_at_the_widths_the_kernel_pins():
    # The engine's own replay of the table contract (`Table.check`: C1, C3, C4) has no point clause, the board prices the op
    # census at the exact widths this record pins, and the price is the one recorded here (the census reads the program, never a
    # point). Fails if the engine starts to refuse a non-dyadic table, prices it at other widths, or its price moves.
    from export_v2 import engine
    eng = engine.load()
    P = eng.tables.Policy.from_json(ND)
    for band in P.bands:
        band.table.check()
    assert [(w, k) for w, k in P.ladder(2048)] == [(r["width"], r["k"]) for r in LADDER]
    assert pr.priced_widths_agree(ND, pr.check_policy(ND, 2048)["exact_ladder"])
    view = eng.policy_view.view(P.with_widths("exact"), 2048, 0.01, "non-dyadic ptp")
    assert (round(view["T"]), view["qubits"]) == RECORDED_PRICE, (round(view["T"]), view["qubits"])


# ---------------------------------------------------------------- verification and publication, end to end (engine)

@pytest.mark.slow
def test_a_non_dyadic_ptp_policy_is_verified_and_published_on_the_ptp_board(ctx, template, monkeypatch, tmp_path):
    # ForShor's build and the ladder module's build are answered here (a printed document with `board_check`, and a lake that
    # succeeds); the gate, the evidence, the re-checks at publication, the engine's price and the request are the real ones.
    # Fails if a non-dyadic PhaseTripleProduct submission stops being verified on its own board's kernel evidence, is published
    # with the STO mirror's name, or loses any board it priced before (the PhaseTripleProduct board at four deltas).
    import test_hybrid_publication as H
    import test_ptp_options as O
    import intake_v2
    state = {"calls": []}

    from export_v2.readout_overlay import VERIFIER_PIN

    real_check_output = intake_v2.subprocess.check_output

    def check_output(cmd, cwd=None, text=None, **kw):
        if Path(str(cwd)) != tmp_path / "forshor":          # git is answered for ForShor's checkout only (the epoch's own reads stay real)
            return real_check_output(cmd, cwd=cwd, text=text, **kw)
        return VERIFIER_PIN + "\n" if cmd[1] == "rev-parse" else ""

    def run(cmd, *, cwd=None, timeout=None, pass_fds=(), stdout_path=None, merge_stderr=False, **kw):
        state["calls"].append(list(cmd))
        Path(stdout_path).write_text("")
        return {"returncode": 0, "outcome": None, "reason": None, "signal": None, "stdout": "", "stderr": ""}

    sent = []

    def request_json(url, token, payload=None):
        if url.endswith("/v2/state"):
            return {"epoch": canon.epoch_of(ctx["model"]), "model": ctx["model"], "baseGeneration": "1",
                    "nextNumbers": {H.LOGIN: 1}, "completedEvaluations": {}, "submissionIds": [],
                    "publication": {"updatedAt": H.AT, "snapshotId": "s" * 64}}
        sent.append(payload)
        return {"snapshotId": "n" * 64, "published": True}

    monkeypatch.setattr(intake_v2.subprocess, "check_output", check_output)
    monkeypatch.setattr(intake_v2.guard, "run", run)
    monkeypatch.setattr(intake_v2, "request_json", request_json)
    monkeypatch.setattr(intake_v2, "_now", lambda: H.AT)
    monkeypatch.setattr(intake_v2, "forshor_build", lambda *a, **kw: ptp_printed_of(ND))
    text = O.ptp_source_of(template)
    work = tmp_path / "verify"
    (work / "forshor-tree" / "ForShor" / "ShorVerification" / "Submission").mkdir(parents=True)
    tree = make_tree(tmp_path / "t")                      # pinned to the epoch this test publishes under
    model = ctx["model"]
    (tree / "lean-toolchain").write_text(model["lean"] + "\n")
    (tree / "lake-manifest.json").write_text(json.dumps({"packages": [{"name": "Fast_multiplication", "rev": model["forshor"]["pin"]}]}))
    (tree / "PROVENANCE.md").write_text(f"- **Base:** upstream `main` at `{model['sto']['commit'][:7]}`\n")
    v = intake_v2.verify_submission(None, lean_policy=text, login=H.LOGIN, tree=tree, workdir=work,
                                    forshor_tree=tmp_path / "forshor", log=lambda s: None)
    v = json.loads(json.dumps(v))
    v["createdAt"] = H.AT
    assert v["pointRule"] == pr.GENERAL and v["board"] == "ptp" and v["envelope"]["harness"] == pr.PTP_HARNESS
    assert state["calls"] == [["lake", "build", "PTPPolicyBoardLadder"]]
    archived = []

    def write(v, check=None, **kind):
        archived.append(kind)
        return {"path": "p", "commit": "e" * 40, "added": True, "duplicates": [], "primitiveFrom": None, "boards": ["ptp"]}

    intake_v2.publish_verification(v, login=H.LOGIN, pull=43, url="http://publisher", token="t", workdir=tmp_path / "pub", head_sha=H.HEAD,
                                   run_id="7", archive_commit="e" * 40, archive_write=write, qualified_in_run=True, log=lambda s: None)
    priced = sent[-1]["priced"]
    assert [(p["board"], p["delta"]) for p in priced] == [("ptp", d) for d in O.mapping.DELTA_KEYS]
    mirror = priced[0]["panel"]["verification"]["stoMirror"]
    assert mirror["harness"] == pr.PTP_HARNESS and mirror["pointRule"] == pr.GENERAL and mirror["claim"] == pr.PTP_CLAIM
    assert mirror["kernel"]["exactLadder"] == LADDER
    top = next(p for p in priced if p["delta"] == "1e-2")
    assert (round(top["row"]["T"]), top["row"]["qubits"]) == RECORDED_PRICE
