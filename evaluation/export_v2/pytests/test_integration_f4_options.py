"""PhaseTripleProduct general points (F4) beside the options a PhaseTripleProduct file takes: the bit-sliced adder, the rotations leaf
(`submittedPhaseLeaf := .rotations m`) and `submittedPrimitive := .catalyticB2`, through the real verification and publication on the
non-dyadic policy of `test_point_rule_ptp` (ForShor's build is answered by the printed document, as there). The signed-product leaf and the
selective kick are refused on this board at the source gate (`scripts/ci/test_integration_matrix.py`).

Each combination ends in one of two ways, and this file pins which: it publishes on the PhaseTripleProduct board with the plain
non-dyadic price composed with the option exactly as the option composes with a dyadic policy, or it is refused by name."""
from __future__ import annotations

import copy
import json
import sys
from pathlib import Path

import pytest

EVALUATION = Path(__file__).resolve().parents[2]
for extra in (EVALUATION, Path(__file__).parent):
    if str(extra) not in sys.path:
        sys.path.insert(0, str(extra))

import intake_v2  # noqa: E402
import test_hybrid_publication as H  # noqa: E402
import test_ptp_options as O  # noqa: E402
from test_hybrid_publication import ctx  # noqa: E402,F401  (fixture)
from test_point_rule import make_tree  # noqa: E402
from test_point_rule_ptp import ND, RECORDED_PRICE, ptp_printed_of  # noqa: E402
from test_primitive_gate import receipts, template  # noqa: E402,F401  (fixtures)
from export_v2 import canon, evidence, mapping, point_rule as pr  # noqa: E402
from export_v2.readout_overlay import VERIFIER_PIN  # noqa: E402
from scripts.ci import policy_source  # noqa: E402

pytestmark = pytest.mark.slow
SLICED_LINE = "def slicedAdd : Bool := true"


def run(case, ctx, receipts, template, monkeypatch, tmp_path, *, doc_of=None, source_of=None):  # noqa: F811
    """(`"published"`, the request sent) or (`"refused"`, the reason) for the non-dyadic policy with the option `case`."""
    lines, keys = {
        "plain": ([], {}),
        "sliced": ([SLICED_LINE], {}),
        "leaf": ([O.leaf_line("fallback")], {"submitted_phase_leaf": O.leaf_selection("fallback")}),
        "b2": ([O.B2_LINE], {k: copy.deepcopy(receipts["b2-ptp"]["compiled"][k]) for k in ("submitted_primitive", "benchmark", "negation")}),
    }[case]
    text = source_of or O.ptp_source_of(template, *lines)
    policy_source.validate(text)                                     # the CI source gate admits the file
    doc = {**(doc_of or ptp_printed_of(ND)), **keys}
    real_check_output = intake_v2.subprocess.check_output

    def check_output(cmd, cwd=None, text=None, **kw):
        if Path(str(cwd)) != tmp_path / "forshor":
            return real_check_output(cmd, cwd=cwd, text=text, **kw)
        return VERIFIER_PIN + "\n" if cmd[1] == "rev-parse" else ""

    def guard_run(cmd, *, cwd=None, timeout=None, pass_fds=(), stdout_path=None, merge_stderr=False, **kw):
        Path(stdout_path).write_text("")
        return {"returncode": 0, "outcome": None, "reason": None, "signal": None, "stdout": "", "stderr": ""}

    sent, archived = [], []

    def request_json(url, token, payload=None):
        if url.endswith("/v2/state"):
            return {"epoch": canon.epoch_of(ctx["model"]), "model": ctx["model"], "baseGeneration": "1",
                    "nextNumbers": {H.LOGIN: 1}, "completedEvaluations": {}, "submissionIds": [],
                    "publication": {"updatedAt": H.AT, "snapshotId": "s" * 64}}
        sent.append(payload)
        return {"snapshotId": "n" * 64, "published": True}

    monkeypatch.setattr(intake_v2.subprocess, "check_output", check_output)
    monkeypatch.setattr(intake_v2.guard, "run", guard_run)
    monkeypatch.setattr(intake_v2, "request_json", request_json)
    monkeypatch.setattr(intake_v2, "_now", lambda: H.AT)
    monkeypatch.setattr(intake_v2, "forshor_build", lambda *a, **kw: copy.deepcopy(doc))
    work = tmp_path / "verify"
    (work / "forshor-tree" / "ForShor" / "ShorVerification" / "Submission").mkdir(parents=True)
    tree = make_tree(tmp_path / "t")
    model = ctx["model"]
    (tree / "lean-toolchain").write_text(model["lean"] + "\n")
    (tree / "lake-manifest.json").write_text(json.dumps({"packages": [{"name": "Fast_multiplication", "rev": model["forshor"]["pin"]}]}))
    (tree / "PROVENANCE.md").write_text(f"- **Base:** upstream `main` at `{model['sto']['commit'][:7]}`\n")
    monkeypatch.setattr(evidence, "stomirror_from_envelope", evidence.stomirror_from_envelope)
    try:
        v = intake_v2.verify_submission(None, lean_policy=text, login=H.LOGIN, tree=tree, workdir=work, forshor_tree=tmp_path / "forshor",
                                        qualify_readout=case in ("leaf", "b2"), log=lambda s: None)
        v = json.loads(json.dumps(v))
        v["createdAt"] = H.AT

        def write(v, check=None, **kind):
            archived.append(kind)
            return {"path": "p", "commit": "e" * 40, "added": True, "duplicates": [], "primitiveFrom": None, "boards": ["ptp"]}

        intake_v2.publish_verification(v, login=H.LOGIN, pull=43, url="http://publisher", token="t", workdir=tmp_path / "pub", head_sha=H.HEAD,
                                       run_id="7", archive_commit="e" * 40, archive_write=write, qualified_in_run=True, log=lambda s: None)
    except (intake_v2.Refused, intake_v2.Incomplete, ValueError) as error:
        return "refused", f"{type(error).__name__}: {getattr(error, 'reason', error)}", None
    return "published", sent[-1], archived[-1] if archived else None


# (T, qubits) at delta 1e-2 on the PhaseTripleProduct board for the non-dyadic policy of `test_point_rule_ptp`, as the engine prices it with
# the option declared; the archive keeps each as an entry of its own axis.
EXPECTED = {
    "plain": ((109496881, 6816), {"readout": "coherent", "primitive": None, "design": None}, None),
    "sliced": ((109483777, 6816), {"readout": "coherent", "primitive": None, "design": None, "adder": "sliced"}, "slicedAdd"),
    "leaf": ((105384402, 6817), {"readout": "coherent", "primitive": None, "design": None,
                                 "leaf": {"schema": "forshor.phase-leaf/v1", "form": "rotations", "method": "fallback"}}, "leaf"),
    "b2": ((109796976, 6840), {"readout": "coherent", "primitive": "catalyticB2", "design": None}, "primitive"),
}


@pytest.mark.parametrize("case", sorted(EXPECTED))
def test_a_non_dyadic_ptp_policy_with_an_option_publishes_the_priced_option(case, ctx, receipts, template, monkeypatch, tmp_path):  # noqa: F811
    # Fails if F4's kernel-checked points stop composing with the option (a refusal, a different price, a lost archive axis), or if the
    # plain price moves off the recorded one.
    outcome, sent, archived = run(case, ctx, receipts, template, monkeypatch, tmp_path)
    assert outcome == "published", sent
    (want_t, want_q), want_archive, key = EXPECTED[case]
    row = next(p for p in sent["priced"] if p["board"] == "ptp" and p["delta"] == "1e-2")
    assert (round(row["row"]["T"]), row["row"]["qubits"]) == (want_t, want_q)
    assert archived == want_archive
    if key:
        assert key in row["panel"]
    assert all("slicedAdd" not in p["panel"] for p in sent["priced"]) or case == "sliced"
    assert row["panel"]["tables"] is not None and row["panel"]["verification"] is not None


def test_the_plain_price_is_the_recorded_one():
    assert EXPECTED["plain"][0] == RECORDED_PRICE


@pytest.mark.parametrize("line,anchor", [
    ("def submittedPhaseLeaf : Shor.PhaseLeaf := .signedProduct", "R:signed-product-ptp"),
    ("def submittedFullRunDesign : Shor.FullRunDesign := { step4 := some .selectiveKick }", "R:"),
])
def test_the_shell_leaf_and_the_kick_are_refused_by_name_on_this_board(template, line, anchor):
    # Fails if a PhaseTripleProduct file declaring the signed-product leaf or a selective kick is accepted at the source gate.
    with pytest.raises(ValueError) as caught:
        policy_source.validate(O.ptp_source_of(template, line))
    assert anchor in str(caught.value) or "not accepted as written" in str(caught.value)
