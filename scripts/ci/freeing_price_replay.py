"""Price-replay oracle (rule-freeing workstream WS-V, stage S0). No Lean runs here and nothing touches the network.

WHAT IT DOES. It re-prices, with the pure-Python pricers of `evaluation/export_v2`, every archived head of a
`submission-results` snapshot (a directory laid out as the branch is) and every `Policy.lean` fixture of
`evaluation/export_v2/pytests/data`, through the PRODUCTION route (`intake_v2.publish_verification`), and freezes the
canonical JSON of the priced panels as sha256 hashes (`freeing_data/price_baseline.json`). The replay then fails on any byte
difference, with a path-level report of which panel moved.

WHAT IS STOOD IN FOR. Lean (`intake_v2.forshor_build` returns the fixture's stored printed export), the STO mirror (a
fixed accepted envelope), the publisher (`intake_v2.request_json` is replaced by a local function that answers
`/v2/state` and captures `/v2/publish`), the receipt origin (`ReceiptOrigin` built from the receipt's own
`ciVerification` stamp), and the clock. For archived heads the stored `verification.json` (policy, printed export, envelope)
and the archived `Policy.lean` / `summary.tex` are the inputs.

ROUTES. `receipt`: an archived head or `archived_measured_*` fixture, published as stored. `synth`: a fixture with a stored
printed export, pushed through `verify_submission` (Lean stubbed) and then `publish_verification`. `gate-only`: a fixture
source with no stored export (it needs Lean to print one): recorded as `blind`, with its gate verdicts instead.
A refusal is a recorded outcome too (type and message hash), so a refusal that changes text or turns into a price is a diff.

MASK. A pin move legitimately rotates, by code, the own `ruleSha256` of `readout_overlay.py` and `primitive_overlay.py` (the
only two modules whose bytes the repin tool edits), wherever it appears in a priced panel's `componentRules`, and the
verifier pin literal. `Mask` is a CHECK on (baseline value, fresh value) pairs, never a blanket blank, and it is tied to the
freeze manifest: it refuses to name a component whose module is FROZEN (`freeing_freeze.py`) but whose fingerprint moved,
it allows a rotation only at `.../ruleSha256`, `.../verifierPin`, `.../forshorCommit` (which carries the pin) or under `/componentRules/`, and only from the baseline's
value of a named component (or the baseline pin) to its current value. T, tKind, qubits and trust of every panel, and the
structure of everything else, are always compared UNMASKED. The mask has been exercised only on synthetic rotations (no real
pin move has been run); a real one must be replayed and reviewed before it is trusted.

COMPLETENESS. `check` fails when a baseline item is missing from the fresh run (unless `--subset` was asked for, which says
so), when an item crashed, or when the corpus or the fixtures have grown (`not in baseline`).

    python scripts/ci/freeing_price_replay.py record --corpus DIR [--jobs 3]      # (re)write the baseline
    python scripts/ci/freeing_price_replay.py check  --corpus DIR [--jobs 3] [--mask M.json] [--subset N]
    python scripts/ci/freeing_price_replay.py item   --corpus DIR --id head:0082340d98c6   # one item, JSON on stdout
"""
from __future__ import annotations

import argparse
import concurrent.futures
import contextlib
import copy
import gzip
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EVAL = ROOT / "evaluation"
DATA = HERE / "freeing_data"
BASELINE = DATA / "price_baseline.json"
FIXTURES = EVAL / "export_v2" / "pytests" / "data"
FROZEN_CLOCK = "2026-11-24T00:00:00Z"
SCHEMA = "freeing.price-baseline/v1"
#: Components whose ruleSha256 a pin move rotates, and the module-level function that names each current value.
MASKABLE = ("primitive", "qft", "readout", "readoutQft", "comparator", "aqft", "fullBoardPrimitive")
PHASE_CACHE = ROOT.parent / "corpus" / "phasecache"

# ---------------------------------------------------------------------------------------------------- environment


def _engine_ready() -> bool:
    try:
        sys.path[:0] = [str(HERE), str(EVAL), str(ROOT / "scripts")]
        import intake_v2  # noqa: F401
        from export_v2 import engine
        engine.load()
        return True
    except Exception:           # no engine or no Qualtran: the oracle cannot run here (hosted CI installs pytest only)
        return False


def canon(value) -> str:
    from export_v2.canon import canonical_json
    return canonical_json(json.loads(json.dumps(value, default=str)))


def sha(value) -> str:
    return hashlib.sha256(canon(value).encode("utf-8")).hexdigest()


# ---------------------------------------------------------------------------------------------------- the mask
def current_components() -> dict:
    """The current `ruleSha256` of each maskable component, read from the code (never hard-coded)."""
    from export_v2 import (aqft_overlay, comparator_overlay, full_board_primitive, primitive_overlay, qft_overlay,
                           readout_overlay, readout_qft_overlay)
    return {"primitive": primitive_overlay.rule_fingerprint(), "qft": qft_overlay.rule_fingerprint(),
            "readout": readout_overlay.rule_fingerprint(), "readoutQft": readout_qft_overlay.rule_fingerprint(),
            "comparator": comparator_overlay.rule_fingerprint(), "aqft": aqft_overlay.rule_fingerprint(),
            "fullBoardPrimitive": full_board_primitive.rule_fingerprint()}


#: component -> the module whose bytes are that component's own fingerprint.
COMPONENT_MODULE = {"primitive": "primitive_overlay.py", "qft": "qft_overlay.py", "readout": "readout_overlay.py",
                    "readoutQft": "readout_qft_overlay.py", "comparator": "comparator_overlay.py", "aqft": "aqft_overlay.py",
                    "fullBoardPrimitive": "full_board_primitive.py"}
ROTATABLE_LAST = ("ruleSha256", "verifierPin", "forshorCommit")   # forshorCommit carries the pin in qualification evidence


def rotatable_path(path: str) -> bool:
    """Only a rule fingerprint, a pin-carrying field or a `componentRules` entry may rotate under a mask."""
    last = path.rsplit("/", 1)[-1].split("[", 1)[0]
    return last in ROTATABLE_LAST or "/componentRules/" in path


class Mask:
    """What a pin move may rotate, as a CHECK on the pair (baseline value, fresh value) at a path, never a blanket blank:
    a value rotates only at a rotatable path (`rotatable_path`), only if it is the baseline's value of a NAMED component and
    the fresh value is that component's current fingerprint (or the baseline pin and the current one). An empty mask
    allows nothing. A component whose module the freeze manifest FROZE cannot be named if its fingerprint moved: that is a
    forbidden edit, not a pin move."""

    def __init__(self, components=(), baseline_rules=None, current_rules=None, baseline_pin=None, current_pin=None, policies=None):
        unknown = set(components) - set(MASKABLE)
        if unknown:
            raise ValueError(f"unknown mask components {sorted(unknown)}; maskable: {list(MASKABLE)}")
        self.components = tuple(components)
        self.rotations = {}                       # baseline value -> current value
        for name in self.components:
            old, new = (baseline_rules or {}).get(name), (current_rules or {}).get(name)
            if old and new:
                if old != new and (policies or {}).get(name) == "frozen":
                    raise ValueError(f"mask names {name!r}, but its module is frozen and its fingerprint moved: a forbidden edit, not a pin move")
                self.rotations[old] = new
        if baseline_pin and current_pin and self.components:
            self.rotations[baseline_pin] = current_pin

    def allows(self, old, new, path=None) -> bool:
        if old == new:
            return True
        return self.rotations.get(old) == new and (path is None or rotatable_path(path))

    @classmethod
    def from_file(cls, path, baseline):
        import freeing_freeze
        from export_v2 import readout_overlay
        spec = json.loads(Path(path).read_text())
        modules = freeing_freeze.load_manifest()["modules"]
        policies = {c: modules[freeing_freeze.EXPORT + m]["policy"] for c, m in COMPONENT_MODULE.items()}
        return cls(spec.get("components", ()), baseline["ruleFingerprints"], current_components(), baseline["pin"],
                   readout_overlay.VERIFIER_PIN, policies)


RULE_KEYS = ("ruleSha256", "synthesisRuleSha256", "phaseRuleSha256", "boundRuleSha256")


def surfaces(obj, pins, path=""):
    """`{json path: value}` of every rule fingerprint (`ruleSha256`-style keys and `componentRules` entries) and every
    string equal to a known verifier pin, in a priced document."""
    out = {}
    if isinstance(obj, dict):
        for k, v in obj.items():
            here = f"{path}/{k}"
            if k in RULE_KEYS and isinstance(v, str):
                out[here] = v
            elif k == "componentRules" and isinstance(v, dict):
                out.update({f"{here}/{c}": s for c, s in v.items()})
            else:
                out.update(surfaces(v, pins, here))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out.update(surfaces(v, pins, f"{path}[{i}]"))
    elif isinstance(obj, str) and obj in pins:
        out[path] = obj
    return out


def blank(obj, paths, path=""):
    if path in paths:
        return "<rotatable>"
    if isinstance(obj, dict):
        return {k: blank(v, paths, f"{path}/{k}") for k, v in obj.items()}
    if isinstance(obj, list):
        return [blank(v, paths, f"{path}[{i}]") for i, v in enumerate(obj)]
    return obj


def known_pins() -> list:
    from export_v2 import readout_overlay, readout_pins
    return sorted({readout_overlay.VERIFIER_PIN} | {pin for pin, _ in readout_pins.RECORDED_READOUT_PAIRS})


def summarise_priced(priced) -> dict:
    panels, pins = [], known_pins()
    for p in priced:
        row, panel = p["row"], p["panel"]
        found = surfaces(panel, pins)
        panels.append({"board": p["board"], "delta": p["delta"], "rowId": row.get("rowId"), "T": row.get("T"),
                       "tKind": row.get("tKind"), "qubits": row.get("qubits"), "trust": row.get("trust"),
                       "panelSha256": sha(panel), "structureSha256": sha(blank(panel, set(found))), "rowSha256": sha(row),
                       "extraSha256": sha({k: v for k, v in p.items() if k not in ("row", "panel")}), "surface": found})
    return {"pricedSha256": sha(priced), "panels": panels}


# ---------------------------------------------------------------------------------------------------- the stand-ins
MIRROR = {"harness": "check_banded_policy", "widths": "exact", "verdict": "accepted", "recordSha256": "b" * 64,
          "claim": "policy-algebra-and-exact-widths"}


@contextlib.contextmanager
def stand_ins(document=None):
    """The publisher and the clock replaced; with `document`, Lean (`forshor_build`) and the STO mirror too. Yields the
    list that captures `/v2/publish` payloads. Everything restored on exit."""
    import intake_v2
    from export_v2 import epoch, evidence
    model = epoch.model_of()
    sent = []

    def request_json(url, token, payload=None):
        if url.endswith("/v2/state"):
            return {"epoch": "e", "model": model, "baseGeneration": "1", "nextNumbers": {}, "completedEvaluations": {},
                    "submissionIds": [], "publication": {"updatedAt": FROZEN_CLOCK, "snapshotId": "s" * 64}}
        if url.endswith("/results/v2/dashboard.json"):
            return {"publication": {"archiveCommit": "a" * 40}}
        sent.append(payload)
        return {"snapshotId": "n" * 64, "published": True}

    saved = (intake_v2.request_json, intake_v2._now, intake_v2.forshor_build, evidence.run_mirror,
             evidence.stomirror_from_envelope, evidence.EvidenceStore.stomirror)
    intake_v2.request_json = request_json
    intake_v2._now = lambda: FROZEN_CLOCK
    if document is not None:
        intake_v2.forshor_build = lambda *a, **kw: copy.deepcopy(document)
        evidence.run_mirror = lambda *a, **kw: {"record": {"verdict": "accepted"}}
        evidence.stomirror_from_envelope = lambda *a: (MIRROR, None)
        evidence.EvidenceStore.stomirror = lambda self, *a: (MIRROR, None)
    try:
        yield sent
    finally:
        (intake_v2.request_json, intake_v2._now, intake_v2.forshor_build, evidence.run_mirror,
         evidence.stomirror_from_envelope, evidence.EvidenceStore.stomirror) = saved


def _error(e) -> dict:
    return {"type": type(e).__name__, "msgSha256": hashlib.sha256(str(e).encode()).hexdigest(),
            "msg": f"{type(e).__name__}: {e}"[:240]}


def rebind_recorded_pairs(v: dict) -> dict:
    """A stored receipt recorded under an EARLIER readout pair, offered as a NEW row (a hybrid is new by construction), has
    to name the current pair. This rewrites exactly the `verifierPin` and the readout `ruleSha256` of the qualification
    evidence from the recorded pair to the current one, nothing else. Used only on the retry after a refusal of a receipt
    that names a recorded pair; the result says so (`rebound`)."""
    from export_v2 import readout_overlay, readout_pins
    pairs = {pin: rule for (pin, rule) in readout_pins.RECORDED_READOUT_PAIRS}
    now_pin, now_rule = readout_overlay.VERIFIER_PIN, readout_overlay.rule_fingerprint()

    def walk(x):
        if isinstance(x, dict):
            if x.get("verifierPin") in pairs:
                if x.get("ruleSha256") == pairs[x["verifierPin"]]:
                    x["ruleSha256"] = now_rule
                x["verifierPin"] = now_pin
            for y in x.values():
                walk(y)
        elif isinstance(x, list):
            for y in x:
                walk(y)
    v = copy.deepcopy(v)
    for key in ("localReadoutQualification", "localComparatorQualification"):
        if key in v:
            walk(v[key])
    return v


def _mentions_recorded_pair(v) -> bool:
    from export_v2 import readout_pins
    text = json.dumps({k: v.get(k) for k in ("localReadoutQualification", "localComparatorQualification")})
    return any(pin in text for (pin, _rule) in readout_pins.RECORDED_READOUT_PAIRS)


def _origin_of(v: dict):
    from export_v2 import receipt_origin
    from export_v2.receipt_origin import ReceiptOrigin
    stamp = v.get("ciVerification") or {}
    body = json.dumps({k: x for k, x in v.items() if k != "ciVerification"}).encode()
    return ReceiptOrigin(identity=lambda h: {f: stamp.get(f) for f in receipt_origin.IDENTITY_FIELDS},
                         fetch=lambda n, r, a: body)


def _publish(sent, v, *, login, pull, head_sha, run_id, origin, qualified_in_run):
    import intake_v2
    with tempfile.TemporaryDirectory() as work:
        intake_v2.publish_verification(v, login=login, pull=pull, url="http://stub", token="x", workdir=Path(work),
                                       head_sha=head_sha, run_id=run_id, archive_commit="a" * 40, origin=origin,
                                       qualified_in_run=qualified_in_run, log=lambda s: None)
    return copy.deepcopy(sent[-1]["priced"])


# ---------------------------------------------------------------------------------------------------- one item
def price_receipt(v: dict, source: str, summary: str | None) -> dict:
    """An archived receipt, published as stored (route `receipt`). When the first attempt is refused and the receipt names a
    recorded earlier readout pair, one retry with the pair rebound to the current one (`rebound`, with the first error)."""
    from export_v2 import epoch
    v = copy.deepcopy(v)
    v["leanSource"] = source
    if summary is not None and "summarySha256" in v:
        v["summarySource"] = summary
    stamp = v.get("ciVerification")
    kw = dict(login=v["login"], pull=int((stamp or {}).get("pullRequest", 1)), head_sha=(stamp or {}).get("headSha") or "c" * 40,
              run_id=str((stamp or {}).get("runId", "1")), qualified_in_run=stamp is None)
    out = {"route": "receipt", "modelEqual": v.get("model") == epoch.model_of(), "rebound": False}

    def attempt(doc):
        with stand_ins() as sent:
            return _publish(sent, doc, origin=None if stamp is None else _origin_of(doc), **kw)

    try:
        priced = attempt(v)
        return {**out, "status": "priced", "error": None, **summarise_priced(priced), "_priced": priced}
    except Exception as e:      # a refusal is a recorded outcome
        first = _error(e)
    if not _mentions_recorded_pair(v):
        return {**out, "status": "refused", "error": first}
    out["rebound"], out["firstError"] = True, first
    try:
        priced = attempt(rebind_recorded_pairs(v))
        return {**out, "status": "priced", "error": None, **summarise_priced(priced), "_priced": priced}
    except Exception as e:
        return {**out, "status": "refused", "error": _error(e)}


def price_synth(name: str, source: str, document: dict) -> dict:
    """A fixture with a stored printed export (route `synth`): `verify_submission` with Lean and the mirror stubbed, then
    `publish_verification` on the receipt it wrote."""
    import intake_v2
    try:
        with stand_ins(document) as sent:
            with tempfile.TemporaryDirectory() as work:
                v = intake_v2.verify_submission(None, lean_policy=source, login="fixture", tree=Path(work), workdir=Path(work) / "w",
                                                forshor_tree=Path(work), qualify_readout=True, publishing=True, log=lambda s: None)
            priced = _publish(sent, v, login="fixture", pull=1, head_sha="c" * 40, run_id="1", origin=None, qualified_in_run=True)
    except Exception as e:
        return {"route": "synth", "status": "refused", "error": _error(e)}
    return {"route": "synth", "status": "priced", "error": None, **summarise_priced(priced), "_priced": priced}


def _fixture_bytes(name: str, ext: str):
    for suffix, opener in ((ext, lambda p: p.read_bytes()), (ext + ".gz", lambda p: gzip.decompress(p.read_bytes()))):
        p = FIXTURES / f"{name}{suffix}"
        if p.exists():
            return opener(p)
    return None


def fixture_names() -> list:
    return sorted({f.name.split(".Policy.lean")[0] for f in FIXTURES.iterdir() if ".Policy.lean" in f.name})


def corpus_heads(corpus: Path) -> list:
    return sorted(p.name for p in (corpus / "results" / "policy-submissions").iterdir() if (p / "verification.json").exists())


def items(corpus: Path) -> list:
    return [f"head:{h}" for h in corpus_heads(corpus)] + [f"fixture:{n}" for n in fixture_names()]


def run_item(item_id: str, corpus: Path) -> dict:
    kind, _, name = item_id.partition(":")
    if kind == "head":
        d = corpus / "results" / "policy-submissions" / name
        v = json.loads((d / "verification.json").read_text())
        source = (d / "Policy.lean").read_text()
        summary = (d / "summary.tex").read_text() if (d / "summary.tex").exists() else None
        return price_receipt(v, source, summary)
    source = _fixture_bytes(name, ".Policy.lean").decode("utf-8")
    stored = _fixture_bytes(name, ".verification.json")
    if stored is not None:                                   # archived_measured_*: a stored receipt
        return price_receipt(json.loads(stored), source, None)
    doc = _fixture_bytes(name, ".json")
    if doc is None:
        return {"route": "gate-only", "status": "blind", "error": None,
                "blindReason": "source-only fixture with no stored printed export: pricing would need Lean to print one; "
                               "covered by the gate-surface digest (freeing_pre_free), not by this replay"}
    d = json.loads(doc)
    return price_synth(name, source, d.get("document", d))


def strip(result: dict) -> dict:
    return {k: v for k, v in result.items() if not k.startswith("_")}


# ---------------------------------------------------------------------------------------------------- baseline and check
def corpus_identity(corpus: Path) -> dict:
    ident = {"heads": len(corpus_heads(corpus))}
    try:
        ident["gitCommit"] = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "origin/submission-results"], capture_output=True,
                                            text=True, check=True).stdout.strip()
    except Exception:
        ident["gitCommit"] = None
    return ident


def _child(item_id: str, corpus: Path) -> dict:
    env = {**os.environ, "FORSHOR_PHASE_CACHE": os.environ.get("FORSHOR_PHASE_CACHE", str(PHASE_CACHE))}
    Path(env["FORSHOR_PHASE_CACHE"]).mkdir(parents=True, exist_ok=True)
    cmd = [sys.executable, str(Path(__file__).resolve()), "item", "--corpus", str(corpus), "--id", item_id]
    done = subprocess.run(cmd, capture_output=True, text=True, env=env)
    if done.returncode:
        return {"status": "crashed", "error": {"type": "ChildExit", "msgSha256": "", "msg": done.stderr[-240:]}}
    return json.loads(done.stdout.splitlines()[-1])


def run_all(corpus: Path, jobs: int, subset=None) -> dict:
    ids = items(corpus)
    if subset:
        ids = ids[:subset // 2] + ids[-(subset - subset // 2):]
    with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
        results = list(pool.map(lambda i: _child(i, corpus), ids))
    return dict(zip(ids, results))


def compare(baseline_items: dict, fresh: dict, mask: Mask | None = None, *, complete: bool = True) -> list:
    """Every difference, as `(item, what, baseline, fresh)`. T, tKind, qubits and trust are compared UNMASKED always. Without
    a mask the whole priced document must be byte-identical (`pricedSha256`). With a mask, a panel may differ only at
    surface paths (rule fingerprints, pins) whose baseline value the mask rotates to its current value, and its structure
    (everything else) must hash identically. Panels are compared by POSITION, with their board, delta and row id, so two
    panels of one board and delta cannot hide each other. `complete`: a baseline item absent from `fresh` is a difference
    (pass False only for a deliberate subset)."""
    diffs = []
    if complete:
        diffs += [(item, "dropped from the replay", old.get("status"), None) for item, old in baseline_items.items() if item not in fresh]
    masked = bool(mask and mask.rotations)
    for item, new in fresh.items():
        old = baseline_items.get(item)
        if old is None:
            diffs.append((item, "not in baseline", None, new.get("status")))
            continue
        for key in ("status", "route", "rebound", "modelEqual"):
            if old.get(key) != new.get(key):
                diffs.append((item, key, old.get(key), new.get(key)))
        for label, o, n in (("refusal text", old.get("error"), new.get("error")), ("first refusal text", old.get("firstError"), new.get("firstError"))):
            if (o or {}).get("msgSha256") != (n or {}).get("msgSha256"):
                diffs.append((item, label, (o or {}).get("msg"), (n or {}).get("msg")))
        if old.get("pricedSha256") == new.get("pricedSha256"):
            continue
        op, np_ = old.get("panels", []), new.get("panels", [])
        if not masked or len(op) != len(np_):
            diffs.append((item, "pricedSha256", old.get("pricedSha256"), new.get("pricedSha256")))
        if len(op) != len(np_):
            diffs.append((item, "panel count", len(op), len(np_)))
            continue
        for i, (a, b) in enumerate(zip(op, np_)):
            k = f"[{i}] {a['board']}/{a['delta']}"
            for field in ("board", "delta", "rowId", "T", "tKind", "qubits", "trust", "extraSha256"):
                if a.get(field) != b.get(field):
                    diffs.append((item, f"panel {k} {field}", a.get(field), b.get(field)))
            if not masked:
                for field in ("panelSha256", "rowSha256"):
                    if a[field] != b[field]:
                        diffs.append((item, f"panel {k} {field}", a[field], b[field]))
                for path in sorted(set(a["surface"]) | set(b["surface"])):
                    if a["surface"].get(path) != b["surface"].get(path):
                        diffs.append((item, f"panel {k} rule {path}", a["surface"].get(path), b["surface"].get(path)))
                continue
            if a["structureSha256"] != b["structureSha256"] or a["rowSha256"] != b["rowSha256"]:
                diffs.append((item, f"panel {k} structure (outside the masked rule and pin values)", a["structureSha256"], b["structureSha256"]))
            for path in sorted(set(a["surface"]) | set(b["surface"])):
                x, y = a["surface"].get(path), b["surface"].get(path)
                if x is None or y is None or not mask.allows(x, y, path):
                    diffs.append((item, f"panel {k} rule {path} moved outside the mask", x, y))
    return diffs


def make_baseline(corpus: Path, results: dict) -> dict:
    from export_v2 import epoch, readout_overlay
    from export_v2.canon import epoch_of
    return {"schema": SCHEMA, "baseCommit": "3fb02c0d255366a9273272b5ef5e7778fa993aad", "epoch": epoch_of(epoch.model_of()),
            "pin": readout_overlay.VERIFIER_PIN,
            "ruleFingerprints": current_components(), "corpus": corpus_identity(corpus), "fixtures": len(fixture_names()),
            "items": {k: strip(v) for k, v in sorted(results.items())}}


def load_baseline() -> dict:
    return json.loads(BASELINE.read_text())


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mode", choices=["record", "check", "item", "list"])
    ap.add_argument("--corpus", type=Path, required=True)
    ap.add_argument("--id")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--mask", help="a mask JSON: {\"components\": [...]} (see Mask)")
    ap.add_argument("--subset", type=int)
    a = ap.parse_args(argv)
    if not _engine_ready():
        print("the engine (Qualtran) is not importable here: the replay oracle cannot run", file=sys.stderr)
        return 3
    if a.mode == "list":
        print("\n".join(items(a.corpus)))
        return 0
    if a.mode == "item":
        print(json.dumps(strip(run_item(a.id, a.corpus)), default=str))
        return 0
    results = run_all(a.corpus, a.jobs, a.subset)
    if a.mode == "record":
        bad = {k: v.get("status") for k, v in results.items() if v.get("status") == "crashed"}
        if bad or a.subset:
            print("refusing to record:", "a subset was asked for" if a.subset else f"{len(bad)} item(s) crashed: {sorted(bad)[:5]}", file=sys.stderr)
            return 2
        import freeing_freeze
        found = freeing_freeze.violations()
        if found:
            print("refusing to record over a forbidden edit:", *found[:5], file=sys.stderr)
            return 2
        DATA.mkdir(exist_ok=True)
        BASELINE.write_text(json.dumps(make_baseline(a.corpus, results), indent=1, sort_keys=True) + "\n")
        print(f"recorded {len(results)} items to {BASELINE}")
        return 0
    baseline = load_baseline()
    diffs = compare(baseline["items"], results, Mask.from_file(a.mask, baseline) if a.mask else None, complete=not a.subset)
    for d in diffs:
        print("DIFF", *d)
    print(f"checked {len(results)} items, {len(diffs)} differences" + (" (a SUBSET: not a full replay, dropped items not reported)" if a.subset else ""))
    return 1 if diffs else 0


if __name__ == "__main__":
    sys.exit(main())
