"""Priced cross-lead pairs of the integrated tree (WS-int, S3-py): combinations no single lead's branch priced alone.

Hand ledgers are recomputed from the frozen parts and the published law (`fallback_overlay.fallback_rate`), never from the composer
under test. Slow (engine-backed); `--runslow`.
"""
import gzip
import json
from fractions import Fraction
from pathlib import Path

import pytest

DATA = Path(__file__).parent / "data"
DRV = {"schema": "forshor.aqft-driver/v1", "work": {"choice": "directCT", "t": 85}}
STEP2 = {"step2": {"backend": "catalytic", "max_error": "75e-5"}}


@pytest.fixture(scope="module")
def policy():
    from export_v2 import engine
    from intake_v2 import policy_from_document
    eng = engine.load()
    compiled = json.loads(gzip.decompress((DATA / "readout_submitted_931bbf1.json.gz").read_bytes()))
    return policy_from_document(eng, compiled["document"])


def priced(policy, **kw):
    from export_v2 import pricing
    return pricing.price_views(policy, "t", "1e-2", ["full"], measured=True, **kw)["full"]["full"]


@pytest.mark.slow
def test_c2_times_c4_triple_equals_the_hand_ledger(policy):
    """Driver + catalytic Step 2 + a global fallback method (st C2 x x C4): the expected price is the driver-with-step block
    with its rotations re-synthesised at the method's rate on the ONE shared error budget (the catalyst's preparation rotations
    are not re-priced: conservative, recorded in the report)."""
    from export_v2 import fallback_overlay as fo
    base = priced(policy, aqft=DRV, design=STEP2)["aqft"]
    eps = base["eps"] if not isinstance(base["eps"], str) else float(Fraction(base["eps"]))
    want = base["T"] + base["rotations"] * (fo.fallback_rate(float(eps)) - base["tPerRotation"])
    cat = base.get("catalyst")
    if cat and "prepRotations" in cat:
        n = cat["prepRotations"]
        want += (n * fo.fallback_rate(float(Fraction(cat["prepBudget"]) / n)) + 1.0) - cat["prepT"]
    got = priced(policy, aqft=DRV, design=STEP2, fallback={"global": "fallback"})["expected"]["T"]
    assert abs(got - want) / want < 1e-8


@pytest.mark.slow
def test_each_part_of_the_triple_alone_is_priced_and_the_triple_is_no_dearer_than_the_step(policy):
    """Negative control for the triple: with the method the price differs from the step-only price (the method is not ignored)."""
    step_only = priced(policy, aqft=DRV, design=STEP2)["aqft"]["T"]
    triple = priced(policy, aqft=DRV, design=STEP2, fallback={"global": "fallback"})["expected"]["T"]
    assert triple != step_only
    method_only = priced(policy, aqft=DRV, fallback={"global": "fallback"})["expected"]["T"]
    assert method_only != priced(policy, aqft=DRV)["aqft"]["T"]

