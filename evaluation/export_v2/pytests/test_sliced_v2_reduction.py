"""The reduction oracle of `sliced_v2` (rule-freeing, row group D): on every sliced shape accepted TODAY the new module must reproduce
`sliced_add_overlay` byte for byte, and every combination still refused must keep its refusal text.

The baseline `data/sliced_v2_reduction_baseline.json` was recorded at the base commit, BEFORE `sliced_v2` or any seam existed, by
running this module's own `outputs()` against the frozen overlay (`python test_sliced_v2_reduction.py record`, from
`evaluation/export_v2/pytests`). A test run recomputes the same outputs through the production seams (`pricing.price_views`,
`pricing.full_hooks`, `mapping.panel_of`, `request.check_sliced_request`, `sliced_v2.check_request`) and compares sha256 of the canonical
JSON, so a seam that changed one byte of an accepted sliced price fails here with the shape's name.
"""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from export_v2 import canon, engine, epoch, mapping, pricing  # noqa: E402

DATA = Path(__file__).parent / "data"
BASELINE = DATA / "sliced_v2_reduction_baseline.json"
POLICY = DATA / "real/1bc92ac6e1e82ba3.policy.json"
DECL = {"declaration": "slicedAdd", "sourceSha256": "ab" * 32}
DESIGN = {"data": {"backend": "catalytic", "target": "approximate", "max_error": "25e-5"}}


def _h(value) -> str:
    return hashlib.sha256(canon.canonical_json(value).encode()).hexdigest()


def _design():
    from export_v2 import full_run_design
    doc = {"schema": "forshor.policy-submission-semiclassical/v1", "submitted_readout": "semiclassical",
           "submitted_full_run": {"schema": "forshor.full-run-selection/v1",
                                  "design": {"schema": "forshor.design-local/v1", "modmul": "reference", "qft": DESIGN}}}
    return full_run_design.design_of(full_run_design.selection_of(doc))


#: name -> (boards, delta key, measured, design?)
PRICED = {
    "coherent-pp-full-1e-2": (["pp", "full"], "1e-2", False, False),
    "coherent-pp-full-3e-4": (["pp", "full"], "3e-4", False, False),
    "coherent-pp-full-1e-4": (["pp", "full"], "1e-4", False, False),
    "coherent-pp-full-1e-6": (["pp", "full"], "1e-6", False, False),
    "readout-pp-full-1e-2": (["pp", "full"], "1e-2", True, False),
    "readout-pp-full-1e-4": (["pp", "full"], "1e-4", True, False),
    "qft-design-pp-full-1e-2": (["pp", "full"], "1e-2", False, True),
    "readoutQft-pp-full-1e-2": (["pp", "full"], "1e-2", True, True),
    "pp-only-1e-2": (["pp"], "1e-2", False, False),
    "full-only-1e-2": (["full"], "1e-2", False, False),
}

#: the combinations the option still refuses, with the exact message, as `sliced_add_overlay.check_request` raises it
STILL_REFUSED = {
    "leaf": dict(leaf=object()),
    "primitive": dict(primitive={"primitive": "catalyticB2"}),
    "synthesis": dict(fallback={"global": "fallback"}),
    "leaf+primitive": dict(leaf=object(), primitive={"primitive": "catalyticB2"}),
    "leaf+fallback": dict(leaf=object(), fallback={"global": "fallback"}),
    "primitive+fallback": dict(primitive={"primitive": "catalyticB2"}, fallback={"global": "fallback"}),
}


def _policy():
    return engine.load().tables.Policy.from_json(json.loads(POLICY.read_text())).with_widths("exact")


def outputs(check_request=None, price_views=None) -> dict:
    """`{shape: sha256 of its canonical panels}` and `{refusal case: message}`: what the pipeline's sliced seams return today."""
    from export_v2 import sliced_add_overlay as sao
    check_request = check_request or sao.check_request
    price_views = price_views or pricing.price_views
    policy = _policy()
    ep = canon.epoch_of(epoch.model_of())
    verification = {"stoMirror": None, "forshorPolicy": None}
    out = {"panels": {}, "refusals": {}}
    for name, (boards, dk, measured, design) in PRICED.items():
        views = price_views(policy, "t", dk, boards, measured=measured, sliced=DECL,
                            **({"design": _design()} if design else {}))
        out["panels"][name] = _h([mapping.panel_of(views[b], epoch=ep, row_id="r" * 40, board=b, delta=dk, verification=verification)
                                  for b in boards])
    for name, kwargs in STILL_REFUSED.items():
        try:
            check_request(DECL, **kwargs)
            out["refusals"][name] = None
        except ValueError as error:
            out["refusals"][name] = str(error)
    return out


@pytest.mark.slow
def test_every_accepted_sliced_shape_prices_byte_for_byte_as_at_the_base_commit():
    want = json.loads(BASELINE.read_text())
    got = outputs()
    assert got["panels"] == want["panels"]


def test_every_refusal_still_refused_keeps_its_text():
    want = json.loads(BASELINE.read_text())
    from export_v2 import sliced_v2
    assert outputs(check_request=sliced_v2.check_request)["refusals"] == want["refusals"]
    assert all(v is not None and v.startswith("R:sliced-") for v in want["refusals"].values())


if __name__ == "__main__":
    if sys.argv[1:] == ["record"]:
        BASELINE.write_text(json.dumps(outputs(), indent=1, sort_keys=True) + "\n")
        print("recorded", BASELINE)
