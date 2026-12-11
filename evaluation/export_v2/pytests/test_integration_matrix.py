"""Pricing-level interaction matrix of the options of the F4 + H3 + shell integration, on the recorded measured export of
`test_hybrid_publication` (the pre-registered instance of CANARY_PLAN_h3.md, K1 to K3): the selective kick at 32, 16, 8 and 4 gradient
bits on Step 2, Step 4 and both, and the signed-product leaf beside the same readout. The gate-level matrix (every pair and triple of
{kick, signed-product leaf, sliced add, catalytic B2, quotient}) is `scripts/ci/test_integration_matrix.py`; F4 general points beside
sliced add, the rotations leaf and B2 are `test_integration_f4_options.py`.

Composition rule pinned here: a kick is priced WITH the signed-product shell (its block carries `shellT`), so the shell leaf beside a
kick is refused by name at the gate (`R:leaf-design`) and the kick's own price is the price of the two together."""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

import test_hybrid_publication as H  # noqa: F401
from test_hybrid_publication import ctx, publisher  # noqa: F401  (fixtures)
from test_kick_publication import with_kick
from test_phase_leaf_publication import BASES, published, with_leaf

from export_v2 import mapping

pytestmark = pytest.mark.slow


def full_row(request):
    return next(p for p in request["priced"] if p["board"] == "full" and p["delta"] == mapping.DESIGN_DELTA)


PLAIN = (3633127264686, 9208)                        # the full board at delta 1e-2 on the recorded measured instance
# (T, Q, kicks taken) of each kick declaration: CANARY_PLAN_h3.md K1 (step4-32), K2 (both-32) and K3 (any width below 32: no turn is
# close enough to a short dyadic angle, so the price is the plain price).
KICKS = {
    "step4-32": ({"step4": 32}, (3632995490672, 9289, 933660)),
    "step2-32": ({"step2": 32}, (3633089754781, 9291, 241605)),
    "both-32": ({"step2": 32, "step4": 32}, (3632957978090, 9291, 1175265)),
    **{f"{spec}-{b}": (({"step4": b} if spec == "step4" else {"step2": b, "step4": b}), (*PLAIN, 0))
       for b in (16, 8, 4) for spec in ("step4", "both")},
}
SHELL = {"full": ((3633127264686, 9208), (3483699830166, 9231)), "pp": ((24921215, 4207), (23661215, 4207))}   # SC3's measured twin


@pytest.mark.parametrize("name", sorted(KICKS))
def test_a_kick_prices_as_pre_registered_at_every_width_and_step(name, ctx, publisher, monkeypatch, tmp_path):  # noqa: F811
    # Fails if a kick's price, its qubits or its taken-kick count moves off the pre-registered K1 to K3 numbers, if a width below 32 takes
    # a kick on this instance, or if the kick moves any other panel (the other boards and deltas are the plain request's).
    kicks, (want_t, want_q, want_kicks) = KICKS[name]
    doc, text, readout = BASES["measured"]()
    _v, plain, _a = published(ctx, publisher, monkeypatch, tmp_path / "plain", doc, text, readout)
    kdoc, ktext = with_kick(doc, text, kicks)
    _v, req, archive = published(ctx, publisher, monkeypatch, tmp_path / "kick", kdoc, ktext, readout)
    p, q = full_row(plain), full_row(req)
    assert (round(p["row"]["T"]), p["row"]["qubits"]) == PLAIN
    assert (round(q["row"]["T"]), q["row"]["qubits"]) == (want_t, want_q)
    block = q["panel"]["fullRun"]["kick"]
    assert block["params"]["kicks"] == want_kicks
    assert archive["steps"] == {s: {"backend": "selective_kick", "max_gradient_bits": b} for s, b in kicks.items()}
    for a, b in zip(plain["priced"], req["priced"]):
        if (a["board"], a["delta"]) != ("full", mapping.DESIGN_DELTA):
            assert a["row"] == b["row"]


def test_the_signed_product_leaf_on_the_same_instance_saves_what_the_two_reports_say(ctx, publisher, monkeypatch, tmp_path):  # noqa: F811
    # Fails if the leaf's price on the pre-registered measured instance moves (SC3's numbers: -149,432,041,432 T and +23 qubits on the
    # full board, -1,260,000 T on the PhaseProduct board).
    from test_signed_product_publication import SELECTION, VALUE
    doc, text, readout = BASES["measured"]()
    _v, plain, _a = published(ctx, publisher, monkeypatch, tmp_path / "plain", doc, text, readout)
    sdoc, stext = with_leaf(doc, text, SELECTION, VALUE)
    _v, req, _a = published(ctx, publisher, monkeypatch, tmp_path / "shell", sdoc, stext, readout)
    for board, (old, new) in SHELL.items():
        a = next(x for x in plain["priced"] if x["board"] == board and x["delta"] == mapping.DESIGN_DELTA)
        b = next(x for x in req["priced"] if x["board"] == board and x["delta"] == mapping.DESIGN_DELTA)
        assert (round(a["row"]["T"]), a["row"]["qubits"]) == old and (round(b["row"]["T"]), b["row"]["qubits"]) == new


def test_the_leaf_beside_a_kick_is_refused_before_it_is_priced(ctx, publisher, monkeypatch, tmp_path):  # noqa: F811
    # Fails if a file that declares both is priced: the kick's own shell covers only its kicking leaves, so the composition is not one
    # of the two published prices and the file is refused by name (`R:leaf-design`) at the source gate.
    from scripts.ci import policy_source
    from test_signed_product_publication import SELECTION, VALUE
    doc, text, readout = BASES["measured"]()
    kdoc, ktext = with_kick(doc, text, {"step4": 32})
    _d, both = with_leaf(kdoc, ktext, SELECTION, VALUE)
    with pytest.raises(ValueError, match="R:leaf-design"):
        policy_source.validate(both.decode())

