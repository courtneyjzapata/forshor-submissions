"""catalyticB2 reprices the PhaseProduct-board row of a full-run submission that declares it.

The standalone B2 price (`primitive_overlay.project`) needs the catalyst preparation's attested Clifford+T words, one per
resolution 4..b, at each delta's own uniform catalyst width b and preparation budget (`primitive_overlay.uniform_b`:
the smallest b whose rounding over every site fits half the rotation pool; the other half is the preparation budget).
On the standalone route they came from the local qualification; on the readout route (the full board's) they are made
HERE: `run_driver` runs `b2_prep_driver.py` as a subprocess (each word from the Ross-Selinger source, by default the
recorded table of the vendored root `data/b2_preparation`, and verified from the exact ring), and `bind` checks the result
against this repository's own b and budget for the same policy at every delta, so a result made for another policy or
precision is refused by name. The words are then handed to `primitive_overlay.project`, which recounts their T and
holds it under the engine's own allowance.
"""
from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from typing import Any, Dict

from . import engine, mapping

SCHEMA = "forshor.b2-catalyst-preparation/v1"
DRIVER = Path(__file__).with_name("b2_prep_driver.py")
#: The word source of the preparation driver. By default the vendored root `data/b2_preparation` (the exact-ring certifier and
#: a `synth/rs.py` that returns the recorded word of `words-v1.json`) with the interpreter that runs this module; the two
#: environment variables name another interpreter and checkout (the certified synthesiser itself) and override it.
VENDORED_ROOT = Path(__file__).with_name("data") / "b2_preparation"
#: sha256 of `words-v1.json`, the table the vendored root's `synth/rs.py` reads (also in `data/b2_preparation/pin.json`).
TABLE_SHA256 = "f536190c2138b4c6b8f10931adb20cb21e3005110b49c6d2f484700348a23e23"
SYNTHBACK_PYTHON = Path(os.environ.get("FORSHOR_SYNTHBACK_PYTHON") or sys.executable)
SYNTHBACK_ROOT = Path(os.environ.get("FORSHOR_SYNTHBACK_ROOT") or VENDORED_ROOT)


class PreparationRefused(ValueError):
    @property
    def cls(self) -> str:
        return str(self).split(": ", 1)[0]


def need(condition, cls: str, why: str) -> None:
    if not condition:
        raise PreparationRefused(f"{cls}: {why}")


def cases(policy) -> Dict[str, Dict[str, Any]]:
    """`{delta: {"b", "budget"}}`: the standalone PhaseProduct board's uniform catalyst width and preparation budget for
    this policy at every delta (`primitive_overlay._schedule` and `uniform_b`, the overlay's own functions)."""
    from . import primitive_overlay
    eng = engine.load()
    import tcost.bloqs  # noqa: F401  (the standalone schedule reads eng.tcost.bloqs)
    from . import pp_provider
    sched = primitive_overlay._schedule(eng, policy if isinstance(policy, pp_provider.PhaseProduct)
                                        else policy.with_widths("exact"), eng.fullalg.HERO_N)
    out = {}
    for key, value in mapping.DELTA_VALUES.items():
        b, budget = primitive_overlay.uniform_b(sched["sites"], Fraction(str(value)))
        out[key] = {"b": b, "budget": str(budget)}
    return out


def run_cases(cases: Dict[str, Dict[str, Any]], *, timeout: int = 3600) -> Dict[str, Any]:
    """Run the driver on `{delta: {"b", "budget"}}`. The driver runs under `SYNTHBACK_PYTHON` with `SYNTHBACK_ROOT/src` on its
    path: through the root's `tools/heavy.py` when the root has one, directly otherwise (the vendored root has none). On the
    vendored root the table is checked against its pinned sha256 first."""
    need(SYNTHBACK_PYTHON.exists() and SYNTHBACK_ROOT.is_dir(), "R:b2-preparation-unpriced",
         f"the certified synthesiser is not on this machine ({SYNTHBACK_PYTHON}); the PhaseProduct row of a catalyticB2 "
         f"submission is not priced without its catalyst preparation words")
    pinned = (SYNTHBACK_ROOT != VENDORED_ROOT
              or sha256((VENDORED_ROOT / "words-v1.json").read_bytes()).hexdigest() == TABLE_SHA256)
    with tempfile.TemporaryDirectory() as tmp:
        req, out = Path(tmp) / "request.json", Path(tmp) / "out.json"
        req.write_text(json.dumps({"cases": cases}))
        env = {**os.environ, "PYTHONPATH": str(SYNTHBACK_ROOT / "src"), "SYNTHBACK_ROOT": str(SYNTHBACK_ROOT),
               "OPENBLAS_NUM_THREADS": "1", "OMP_NUM_THREADS": "1", "VECLIB_MAXIMUM_THREADS": "1",
               "PYTHONDONTWRITEBYTECODE": "1"}
        heavy = SYNTHBACK_ROOT / "tools" / "heavy.py"
        cmd = [str(SYNTHBACK_PYTHON), "-B", str(DRIVER), str(req), str(out)]
        if heavy.is_file():
            cmd = [str(SYNTHBACK_PYTHON), "-B", str(heavy), "--", *cmd]
        done = subprocess.run(cmd, env=env, capture_output=True, text=True, timeout=timeout) if pinned else None
        need(pinned and done.returncode == 0 and out.exists(), "R:b2-preparation",
             f"the preparation synthesiser failed: {(done.stderr or done.stdout)[-400:]}" if pinned
             else "the recorded preparation words are not the pinned table")
        return json.loads(out.read_text())


def run_driver(policy, *, timeout: int = 3600) -> Dict[str, Any]:
    """Make the preparation words for this policy's four cases (`run_cases`); a word source that is not on this machine is
    refused by name (the caller reports it as incomplete)."""
    return run_cases(cases(policy), timeout=timeout)


def bind(result, policy) -> Dict[str, Dict[str, str]]:
    """`{delta: words}` for `primitive_overlay.project`, or refuse by name: the result must be this driver's, for this
    policy's b and budget at every delta."""
    need(isinstance(result, dict) and result.get("schema") == SCHEMA, "R:b2-preparation", f"not a {SCHEMA} result")
    need(result.get("provenance", {}).get("driverSha256") == sha256(DRIVER.read_bytes()).hexdigest(), "R:b2-preparation",
         "the preparation words were made by another version of b2_prep_driver.py")
    want = cases(policy)
    got = result.get("cases") or {}
    need(sorted(got) == sorted(want), "R:b2-preparation", f"the preparation covers {sorted(got)}, not {sorted(want)}")
    out = {}
    for key, c in want.items():
        g = got[key]
        need(g.get("b") == c["b"] and g.get("budget") == c["budget"] and g.get("metric") == "op_projective"
             and Fraction(g.get("wordTolerance", "0")) == Fraction(c["budget"]) / (c["b"] - 3), "R:b2-preparation",
             f"the preparation at delta {key} was made for b = {g.get('b')}, budget {g.get('budget')}, not b = {c['b']}, "
             f"budget {c['budget']}")
        out[key] = dict(g["words"])
    return out
