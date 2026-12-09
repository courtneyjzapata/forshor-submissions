"""freeing:b2-lift. A design beside `.catalyticB2` (or the `.uniform` leaf) takes a PhaseProduct entry that carries the same primitive.

Every case runs the real source gate, the real verifier lexical stage, `intake_v2.verify_submission` with the entry's bundle (`export_v2.pp_input`),
`intake_v2.publish_verification` and the real `archive_policy.write_policy` (`pp_entry=`, over a real archive checkout holding a REAL plain entry written by
the same writer). ForShor's build, the STO mirror and the catalyst words are stood in for (the recorded documents of `data/`), as in the audit-fix tests.
No Lean runs.

  * the design is published as a full-only variant of the entry (boards `["full"]`, `primitiveFrom` the entry) and its full-run price is the price of
    the same design without an entry (the direct route): the entry supplies mirror evidence only, nothing of its price enters the design's;
  * an entry priced without the primitive, or a design that declares none beside an entry that carries it, is refused (`R:pp-input-kind`) at the verify
    job and at the archive; a design without an entry is `R:pp-input-missing`, an entry without a design `R:pp-input-unused`.

    PYTHONPATH=. python -m pytest export_v2/pytests/test_b2_lift.py -q --runslow      (from evaluation/)
"""
from __future__ import annotations

import copy
import gzip
import json
import re
import sys
import tempfile
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
EVAL, ROOT = HERE.parents[1], HERE.parents[2]
for p in (EVAL, ROOT, HERE, ROOT / "scripts", ROOT / "scripts" / "ci", EVAL / "starter" / "pack" / "harness"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))
import archive_policy as ap  # noqa: E402
import intake_v2  # noqa: E402
import policy_source as ps  # noqa: E402
import policy_verifier as pv  # noqa: E402
from export_v2 import canon, epoch, evidence  # noqa: E402
from test_audit_fix import doc_of, text_of  # noqa: E402
from test_primitive_gate import receipts  # noqa: E402,F401  (fixture)

DATA = HERE / "data"
PP_HEAD, HEAD = "d" * 40, "c" * 40
LOGIN, AT = "matrix", "2026-12-08T12:00:00Z"
ENTRY_LINE = f'def phaseProductEntry : String := "{PP_HEAD}"\n'


def named(text: str) -> str:
    return text.replace("\nend PolicySubmission", "\n" + ENTRY_LINE + "end PolicySubmission", 1)


class Route:
    """The two-job route over stand-ins: `entry(kw)` writes a real PhaseProduct entry, `design(kw, bundle)` verifies and publishes a design on it."""

    def __init__(self, monkeypatch, tmp_path):
        self.mp, self.tmp, self.sent, self.n = monkeypatch, tmp_path, [], 0
        model = epoch.model_of()
        mirror = {"harness": "check_banded_policy", "widths": "exact", "verdict": "accepted", "recordSha256": "b" * 64,
                  "claim": "policy-algebra-and-exact-widths", "ran": {}}
        self.state = {"epoch": canon.epoch_of(model), "model": model, "baseGeneration": "1", "nextNumbers": {LOGIN: 1}, "completedEvaluations": {},
                      "submissionIds": [PP_HEAD], "publication": {"updatedAt": AT, "snapshotId": "s" * 64}}

        def request_json(url, token, payload=None):
            if url.endswith("/v2/state"):
                return self.state
            self.sent.append(payload)
            return {"snapshotId": "n" * 64, "published": True}
        monkeypatch.setattr(intake_v2, "request_json", request_json)
        monkeypatch.setattr(intake_v2, "_now", lambda: AT)
        monkeypatch.setattr(evidence, "stomirror_from_envelope", lambda *a, **k: (mirror, None))
        monkeypatch.setattr(evidence.EvidenceStore, "stomirror", lambda self, *a, **k: (mirror, None))
        monkeypatch.setattr(evidence, "run_mirror", lambda *a, **k: {"record": {"verdict": "accepted"}})
        monkeypatch.setattr(intake_v2, "forshor_record", lambda eng, P, doc, pin: {
            "verified": True, "bandsAgree": True, "irPriceAgrees": True, "claim": evidence.FORSHOR_CLAIM, "forshorCommit": pin})
        prep = json.loads(gzip.decompress((DATA / "b2_preparation_template.json.gz").read_bytes()))
        monkeypatch.setattr(intake_v2, "b2_preparation_result", lambda P: copy.deepcopy(prep))

    def verify(self, text, doc, bundle=None, readout=True):
        self.mp.setattr(intake_v2, "forshor_build", lambda *a, **k: copy.deepcopy(doc))
        tmp = Path(tempfile.mkdtemp(dir=self.tmp))
        v = intake_v2.verify_submission(None, lean_policy=text, login=LOGIN, tree=tmp, workdir=tmp / "w", forshor_tree=tmp, qualify_readout=readout,
                                        log=lambda s: None, **({"pp_entry_dir": bundle} if bundle else {}))
        return v, tmp

    def publish(self, v, tmp, head, write):
        del self.sent[:]
        intake_v2.publish_verification(v, login=LOGIN, pull=43, url="http://p", token="t", workdir=tmp / "pub", head_sha=head, run_id="7",
                                       archive_commit="e" * 40, archive_write=write, qualified_in_run=True, log=lambda s: None)
        return self.sent[-1]

    def checkout(self, name):
        d = self.tmp / name
        (d / Path(ap.INDEX_PATH).parent).mkdir(parents=True)
        return d

    def writer(self, checkout, head, record):
        def write(v, check=None, **kind):
            variant = {}
            ap.write_policy(checkout, v, login=LOGIN, pull=43, head_sha=head, run_id="7", source=v["leanSource"], summary=None, variant=variant,
                            check=check, published_ids={PP_HEAD}, retired_ids=set(), **kind)
            entry = next(p for p in ap.read_index(checkout)["policies"] if p["policy_id"] == head)
            record.update(entry=entry, variant=variant)
            return {"path": "p", "commit": "e" * 40, "added": True, "duplicates": [], "primitiveFrom": variant.get("primitiveFrom"), "boards": variant.get("boards")}
        return write

    def entry(self, name, **kw):
        """A REAL plain entry of the policy declared by `kw` (the PhaseProduct-row axes only), by the real writer; returns (checkout, bundle dir)."""
        checkout = self.checkout(name)
        text, doc = text_of(**kw), doc_of(**kw)
        ps.validate(text)
        v, tmp = self.verify(text, doc)
        v["createdAt"] = "2026-12-01T10:00:00Z"
        self.publish(v, tmp, PP_HEAD, self.writer(checkout, PP_HEAD, {}))
        bundle = self.tmp / (name + "-bundle")
        bundle.mkdir()
        entry = next(p for p in ap.read_index(checkout)["policies"] if p["policy_id"] == PP_HEAD)
        (bundle / "entry.json").write_text(json.dumps(entry))
        for part in ("verification", "policy"):
            (bundle / f"{part}.json").write_text((checkout / ap.DIR / PP_HEAD / f"{part}.json").read_text())
        (bundle / "lookup.json").write_text(json.dumps({"schema": "forshor.pp-entry-lookup/v1", "id": PP_HEAD, "found": True, "archiveCommit": "e" * 40}))
        return checkout, bundle

    def design(self, checkout, bundle, **kw):
        text = named(text_of(**kw))
        ps.validate(text)
        v, tmp = self.verify(text, doc_of(**kw), bundle)
        record = {}
        payload = self.publish(v, tmp, HEAD, self.writer(checkout, HEAD, record))
        return payload, record

    def direct(self, **kw):
        """The same design priced on the direct route: no entry, both boards (the pre-rule composer)."""
        text = text_of(**kw)
        ps.validate(text)
        v, tmp = self.verify(text, doc_of(**kw))
        return self.publish(v, tmp, HEAD, lambda v, check=None, **kind: {"path": "p", "commit": "e" * 40, "added": True, "duplicates": [],
                                                                        "primitiveFrom": None, "boards": None})


@pytest.fixture
def route(monkeypatch, tmp_path, receipts):  # noqa: F811
    return Route(monkeypatch, tmp_path)


#: designs beside catalyticB2 the pricers accept (the dead rows of the entry rule): a method at the global, family and step scopes, the uniform leaf beside a
#: family's method, the HRS comparator on both routes beside a method.
SHAPES = [
    ("a global method", dict(meas=True, b2=True, design=("synthesis=fb",))),
    ("a family's method", dict(meas=True, b2=True, design=("dataRot=fb",))),
    ("a step's method", dict(meas=True, b2=True, design=("step2=fb",))),
    ("the uniform leaf and a family's method", dict(meas=True, leaf="uni", design=("dataRot=fb",))),
    ("a catalytic step and a global method", dict(meas=True, b2=True, design=("step1=cat", "synthesis=fb"))),
    ("the measured comparator and a global method", dict(meas=True, hyb=True, b2=True, design=("synthesis=fb",))),
    ("the coherent comparator and a global method", dict(hyb=True, b2=True, design=("synthesis=fb",))),
]
ENTRY_OF = lambda kw: {k: kw[k] for k in ("b2", "leaf") if k in kw}      # noqa: E731  (the PhaseProduct-row axes the entry must carry)


@pytest.mark.slow
@pytest.mark.parametrize("what,kw", SHAPES, ids=[s[0] for s in SHAPES])
def test_a_design_beside_catalytic_b2_is_a_full_only_variant_of_an_entry_that_carries_it(what, kw, route):
    checkout, bundle = route.entry("b2", **ENTRY_OF(kw))
    assert ap.entry_kind(next(p for p in ap.read_index(checkout)["policies"]))["fullPrimitive"] == "catalyticB2"
    payload, record = route.design(checkout, bundle, **kw)
    assert record["variant"] == {"boards": ["full"], "primitiveFrom": PP_HEAD}, what
    assert record["entry"][ap.PP_ENTRY_KEY] == PP_HEAD and record["entry"]["fullPrimitive"] == "catalyticB2", what
    assert [(p["board"], p["delta"]) for p in payload["priced"] if p["board"] != "full"] == [], "no PhaseProduct panel on a variant"
    assert payload["submission"]["primitiveFrom"] == PP_HEAD and payload["archive"]["primitive"]["backend"] == "catalytic-b2"
    direct = route.direct(**kw)
    full = lambda req: {p["delta"]: (p["row"]["T"], p["row"]["qubits"]) for p in req["priced"] if p["board"] == "full"}      # noqa: E731
    got, want = full(payload), full(direct)
    assert want and all(got[d] == want[d] for d in got), (what, got, want)          # the entry-composed price is the direct route's, delta by delta


@pytest.mark.slow
def test_an_entry_and_a_design_that_declare_different_primitives_are_refused(route):
    kw = dict(meas=True, b2=True, design=("synthesis=fb",))
    plain_checkout, plain_bundle = route.entry("plain")                             # an entry priced without the primitive
    with pytest.raises(intake_v2.Refused, match="R:pp-input-kind"):                 # the verify job
        route.verify(named(text_of(**kw)), doc_of(**kw), plain_bundle)
    b2_checkout, b2_bundle = route.entry("b2", b2=True)
    bare = dict(meas=True, design=("synthesis=fb",))                                # a design that declares none, beside an entry that carries it
    with pytest.raises(intake_v2.Refused, match="R:pp-input-kind"):
        route.verify(named(text_of(**bare)), doc_of(**bare), b2_bundle)
    # the archive says the same where the verify job was not run against the entry (a bundle that was not fetched)
    v, tmp = route.verify(named(text_of(**kw)), doc_of(**kw))
    with pytest.raises(ap.PPInputRefused, match="R:pp-input-kind"):
        route.publish(v, tmp, HEAD, route.writer(plain_checkout, HEAD, {}))
    v, tmp = route.verify(named(text_of(**bare)), doc_of(**bare))
    with pytest.raises(ap.PPInputRefused, match="R:pp-input-kind"):
        route.publish(v, tmp, HEAD, route.writer(b2_checkout, HEAD, {}))
    assert [p["policy_id"] for p in ap.read_index(plain_checkout)["policies"]] == [PP_HEAD], "a refusal writes nothing"


@pytest.mark.slow
def test_the_uniform_leaf_and_catalytic_b2_are_one_primitive(route):
    leaf_checkout, leaf_bundle = route.entry("uniform", leaf="uni")
    payload, record = route.design(leaf_checkout, leaf_bundle, meas=True, b2=True, design=("synthesis=fb",))      # declared as catalyticB2 beside a uniform entry
    assert record["variant"] == {"boards": ["full"], "primitiveFrom": PP_HEAD}
    b2_checkout, b2_bundle = route.entry("b2again", b2=True)
    payload, record = route.design(b2_checkout, b2_bundle, meas=True, leaf="uni", design=("synthesis=fb",))        # and the reverse
    assert record["variant"] == {"boards": ["full"], "primitiveFrom": PP_HEAD}


def test_the_verifier_reads_a_design_beside_catalytic_b2_like_any_design():
    def lexical(text):
        d = Path(tempfile.mkdtemp())
        (d / Path(pv.SUBMISSION).parent).mkdir(parents=True, exist_ok=True)
        (d / pv.SUBMISSION).write_text(text)
        got = pv.pp_input_problem(d)
        return (re.search(r"R:[\w-]+", got) or [None])[0] if got else None
    kw = dict(meas=True, b2=True, design=("synthesis=fb",))
    assert lexical(text_of(**kw)) == "R:pp-input-missing"
    assert lexical(named(text_of(**kw))) is None
    assert lexical(named(text_of(b2=True))) == "R:pp-input-unused"                   # the entry beside the primitive and no design
