"""The fifth recorded readout pair (`export_v2/readout_pins.py`): the pin before the move to ForShor b5f9485 (the policy option
combinations, ForShor PR #98), ForShor 624ea86.

No measured receipt was archived on `origin/submission-results` under this pair (the archive at b08fef7 holds none), so the
ledger gains no object for it and there is no archived fixture. What is tested is the pair itself: it is recorded, it is not the
current pair, evidence naming it is admitted only when stored and listed, and a verification made now cannot name it.

    python -m pytest export_v2/pytests/test_readout_pins_624.py -q     (from evaluation/)
"""
import gzip
import json
from pathlib import Path
import sys

import pytest

EVAL = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(EVAL))
from export_v2 import readout_pins  # noqa: E402

DATA = Path(__file__).parent / "data"
SIXTWO = ("624ea86ce73cf508fa0906be05190beb9d5f8570", "85b9e94cc62b15e6c1e135d0556bff4844347ab5998529d6469c4d323abd734f")


@pytest.fixture(scope="module")
def evidence_at_624():
    """An evidence object of the right shape (taken from the archived 99f671f receipt) with its pair moved to the 624ea86 pair."""
    v = json.loads(gzip.decompress((DATA / "archived_measured_c1c4539ed217.verification.json.gz").read_bytes()))
    return {**v["localReadoutQualification"]["evidence"], "verifierPin": SIXTWO[0], "ruleSha256": SIXTWO[1]}


def test_the_624ea86_pair_is_recorded_and_is_not_the_current_pair():
    # Fails if the pair is dropped from the recorded pairs, or is still the operational pin after the move.
    assert SIXTWO in readout_pins.RECORDED_READOUT_PAIRS
    assert readout_pins.current_pair() != SIXTWO


def test_unlisted_624ea86_evidence_is_refused_and_a_verification_made_now_cannot_name_the_pair(evidence_at_624):
    # Fails if evidence under this pair is admitted without being in the ledger, or a new verification may name the old pair.
    assert readout_pins.pair_of(evidence_at_624) == SIXTWO and readout_pins.is_recorded(evidence_at_624)
    assert readout_pins.evidence_sha256(evidence_at_624) not in readout_pins.RECORDED_READOUT_EVIDENCE
    cur = readout_pins.current_pair()
    derived = {**evidence_at_624, "verifierPin": cur[0], "ruleSha256": cur[1]}
    for stored in (True, False):
        with pytest.raises(ValueError) as caught:
            readout_pins.admit(evidence_at_624, derived, stored_evidence=stored)
        assert str(caught.value) == readout_pins.RECORDED_ONLY
