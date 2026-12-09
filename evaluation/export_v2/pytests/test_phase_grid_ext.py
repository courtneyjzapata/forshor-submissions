"""The catalytic steps' W grid extended on its lower side (`phase_grid_ext`, row H2): the dispatch (only a stock lower-edge
refusal is retried), the lowered grid (rule texts, edge, restored globals), and, on the engine, a real lowered-edge price
against the brute-force minimum, with the stock price untouched where the stock rule prices. Every test names the
production change that would fail it.
"""
import gzip
import json
from fractions import Fraction
from pathlib import Path

import pytest

from export_v2 import engine, leaf_census, phase_grid_ext as pg, phase_overlay as po, readout_qft_overlay as rq

DATA = Path(__file__).parent / "data"

STOCK_CHOICE = ("phase-product step 'step1': the cheapest (W, G) = (32, 13) within max_error '49e-4' lies on the edge of the grid "
                "W in [32, 64], G in [10, 22] (grid edge; reported, not priced)")
STOCK_SHAPE = ("phase-product step 'step2': the cheapest W = 32 within max_error '1e-3' lies on the edge of the grid "
               "W in [32, 64] (grid edge; reported, not priced)")


# --------------------------------------------------------------------------- which refusals are the lower edge
@pytest.mark.parametrize("text", [STOCK_CHOICE, STOCK_SHAPE])
def test_the_stock_lower_edge_refusals_are_recognised(text):
    """Fails if the retry is not triggered by the single-shape or the per-shape lower-edge refusal."""
    assert pg.is_lower_edge_refusal(ValueError(text))


@pytest.mark.parametrize("text", [
    STOCK_CHOICE.replace("(32, 13)", "(64, 13)"),                      # the upper W edge stays refused
    STOCK_SHAPE.replace("W = 32", "W = 64"),
    STOCK_CHOICE.replace("(32, 13)", "(40, 22)"),                     # a G edge of an interior W
    ("phase-product step 'step2': shape 12x12's cheapest guard G = 3 (W = 32) within max_error '1e-3' lies on the edge of its "
     "grid G in [3, 40] (grid edge; reported, not priced)"),
    "phase-product step 'step2': no gradient width W in [32, 64] and guard G fits its max_error '1e-12'; the allowance is too "
    "small and the step is refused, not priced",
    STOCK_CHOICE.replace("[32, 64]", "[4, 64]").replace("(32, 13)", "(4, 13)"),   # the lowered grid's own edge
    STOCK_CHOICE.replace("(grid edge; reported, not priced)", ""),
    "R:cma-grid-edge: a cma leaf's cheapest W = 64 lies on the edge of the grid W in [4, 64]",
])
def test_every_other_refusal_is_not_retried(text):
    """Fails if the retry also fired on the upper W edge, a G edge, an infeasible allowance, the lowered grid's own edge or a
    refusal of the PhaseProduct board's grid: a design refused for any of those must stay refused with its own text."""
    assert not pg.is_lower_edge_refusal(ValueError(text))


# --------------------------------------------------------------------------- the lowered grid
def test_the_lowered_grid_states_its_edge_and_restores_the_stock_one():
    """Fails if a texts or the range stays lowered after the call (a leak would lower every later price in the process)."""
    before = (po.W_RANGE, po.CHOICE_RULE, po.SHAPE_GRID_RULE, po.SHAPE_CHOICE_RULE)
    with pg.lowered_edge(16):
        assert po.W_RANGE == (16, 64) and [(W, 0) for W in range(16, 65)][0][0] == po.default_grid(30)[0][0]
        for text in (po.CHOICE_RULE, po.SHAPE_GRID_RULE, po.SHAPE_CHOICE_RULE):
            assert "W in [16, 64]" in text and "[32, 64]" not in text
    assert (po.W_RANGE, po.CHOICE_RULE, po.SHAPE_GRID_RULE, po.SHAPE_CHOICE_RULE) == before
    with pytest.raises(RuntimeError, match="boom"):
        with pg.lowered_edge():
            raise RuntimeError("boom")
    assert (po.W_RANGE, po.CHOICE_RULE, po.SHAPE_GRID_RULE, po.SHAPE_CHOICE_RULE) == before


@pytest.mark.parametrize("bad", [3, 0, 32, 33, 64, True, "16", 16.0, None])
def test_an_edge_outside_the_floor_and_the_stock_edge_is_refused(bad):
    """Fails if the lowered edge may go below the floor 4 (the catalyst's W - 3 preparation rotations), reach or pass the stock
    edge, or be a non-integer."""
    with pytest.raises(ValueError, match="lowered W edge"):
        with pg.lowered_edge(bad):
            pass


# --------------------------------------------------------------------------- the dispatch
def test_a_priced_call_is_made_once_and_untouched():
    """Fails if a stock price is called twice or altered."""
    calls = []

    def fn(*a, **k):
        calls.append((a, k))
        return {"T": 1.0}

    assert pg.priced(fn, 1, x=2) == {"T": 1.0} and calls == [((1,), {"x": 2})]


def test_a_stock_lower_edge_refusal_is_retried_once_on_the_lowered_grid():
    """Fails if the retry runs on the stock grid, runs twice, or leaves the result unstamped."""
    seen = []

    def fn():
        seen.append(po.W_RANGE)
        if po.W_RANGE == (32, 64):
            raise po.PhaseOverlayRefused(STOCK_CHOICE)
        return {"pricingRule": "x", "ruleSha256": "0" * 64,
                "phaseSteps": {"rule": po.RULE_PHASE, "ruleSha256": "1" * 64, "steps": {}, "choiceRule": po.CHOICE_RULE}}

    out = pg.priced(fn)
    assert seen == [(32, 64), (pg.EDGE_FLOOR, 64)]
    assert out["ruleSha256"] == out["phaseSteps"]["ruleSha256"] == pg.rule_fingerprint()
    assert pg.edge_of(out) == pg.EDGE_FLOOR and po.W_RANGE == (32, 64)


@pytest.mark.parametrize("text", [STOCK_CHOICE.replace("(32, 13)", "(64, 13)"), "R:something: other"])
def test_another_refusal_propagates_without_a_retry(text):
    """Fails if a design refused for another reason is priced again (or at the lowered grid)."""
    calls = []

    def fn():
        calls.append(po.W_RANGE)
        raise po.PhaseOverlayRefused(text)

    with pytest.raises(po.PhaseOverlayRefused) as error:
        pg.priced(fn)
    assert str(error.value) == text and calls == [(32, 64)]


def test_a_refusal_of_the_lowered_grid_is_the_lowered_one():
    """Fails if the second refusal is swallowed or replaced by the stock one: the lowered grid's own edge names its grid."""
    def fn():
        if po.W_RANGE == (32, 64):
            raise po.PhaseOverlayRefused(STOCK_CHOICE)
        raise po.PhaseOverlayRefused(STOCK_CHOICE.replace("[32, 64]", "[4, 64]").replace("(32, 13)", "(4, 13)"))

    with pytest.raises(po.PhaseOverlayRefused, match=r"grid W in \[4, 64\]|grid W in \[4, 64\]"):
        pg.priced(fn)
    assert po.W_RANGE == (32, 64)


def test_the_fingerprint_moves_with_these_bytes_and_with_the_phase_overlay(monkeypatch):
    """Fails if the module's identity ignores its own bytes or the overlay it lowers."""
    base = pg.rule_fingerprint()
    monkeypatch.setattr(po, "rule_fingerprint", lambda: "f" * 64)
    assert pg.rule_fingerprint() != base


# --------------------------------------------------------------------------- on the engine
@pytest.fixture(scope="module")
def priced():
    from intake_v2 import policy_from_document

    eng = engine.load()
    compiled = json.loads(gzip.decompress((DATA / "readout_submitted_931bbf1.json.gz").read_bytes()))
    policy = policy_from_document(eng, compiled["document"]).with_widths("exact")
    return policy, eng.fullalg.price_full(policy, 2048, 1e-2, detail=True)


@pytest.fixture
def three_rounds(priced, monkeypatch):
    """Step 1 on its first three rounds: a census small enough that its cheapest W lies below the stock grid (the real
    census has 5e9 sites, whose cheapest W is 40; no real design reaches the lower edge yet)."""
    policy, coherent = priced
    full = leaf_census.leaf_census(policy, coherent, "step1")
    pc, rounds = full.per_call, 3
    cut = leaf_census.Census("step1", rounds, full.sites // full.calls * rounds, full.leaves_per_call,
                             per_call=leaf_census._Rounds(pc._weights, pc._rs[:rounds], pc._N), fact=full.fact)
    row = dict(leaf_census.part_of(coherent, "step1"), rotations=cut.sites)
    monkeypatch.setattr(leaf_census, "leaf_census", lambda *a, **k: cut)
    monkeypatch.setattr(leaf_census, "part_of", lambda *a, **k: row)
    return policy, coherent


def _step(max_error, **extra):
    return {"backend": "catalytic", "max_error": max_error, **extra}


@pytest.mark.slow
def test_a_small_census_is_refused_by_the_stock_rule_and_priced_on_the_lowered_grid(three_rounds):
    """Fails if the retry does not price the shape the stock rule refuses, picks a point that is not the lexicographic minimum
    of the wide grid, or moves the W grid's upper edge or the G range."""
    policy, coherent = three_rounds
    design = {"step1": _step("49e-4")}
    with pytest.raises(rq.ReadoutQftRefused) as stock:
        rq.project(policy, coherent, design)
    assert pg.is_lower_edge_refusal(stock.value)
    got = pg.priced(rq.project, policy, coherent, design)
    step = got["phaseSteps"]["steps"]["step1"]
    assert 4 < step["W"] < 32 and step["grid"]["W"] == [4, 64] and step["grid"]["G"] == [10, 22]
    assert pg.edge_of(got) == 4 and "W in [4, 64]" in got["phaseSteps"]["choiceRule"]
    assert got["ruleSha256"] == got["phaseSteps"]["ruleSha256"] == pg.rule_fingerprint()
    # the brute-force lexicographic minimum of (sum Ands, W, G) over the whole wide grid within the allowance
    grid = [(W, G) for W in range(4, 65) for G in range(10, 23)]
    census = po.step_census(policy, coherent, "step1", grid=grid)
    allowance = po.allowance_of("step1", "49e-4")
    feasible = [((ands, W, G), units) for (W, G), (ands, _nu, units) in census["totals"].items()
                if 2 * po.PI_UP * units / (1 << W) <= allowance]
    best = min(feasible)[0]
    assert (step["ands"], step["W"], step["G"]) == best
    # the turn digests and the word width are the stock grid's (f_top = max(W + G) + 1 does not move)
    assert step["turnBits"] == 64 + 22 + 1
    assert po.W_RANGE == (32, 64) and "[32, 64]" in po.CHOICE_RULE


@pytest.mark.slow
def test_the_lowered_price_equals_the_stock_overlay_run_on_the_same_grid(three_rounds, monkeypatch):
    """Fails if the lowered route differs from `phase_overlay` itself run with W_RANGE and its three texts lowered by hand
    (the site's fixture route), other than in the stamped hashes."""
    policy, coherent = three_rounds
    design = {"step1": _step("49e-4")}
    ours = pg.priced(rq.project, policy, coherent, design)
    monkeypatch.setattr(po, "W_RANGE", (4, 64))
    for name in ("CHOICE_RULE", "SHAPE_GRID_RULE", "SHAPE_CHOICE_RULE"):
        monkeypatch.setattr(po, name, getattr(po, name).replace("[32, 64]", "[4, 64]"))
    by_hand = rq.project(policy, coherent, design)
    for block in (ours, by_hand):
        block.pop("ruleSha256")
        block["phaseSteps"].pop("ruleSha256")
    assert json.dumps(ours, sort_keys=True, default=str) == json.dumps(by_hand, sort_keys=True, default=str)


@pytest.mark.slow
def test_a_price_the_stock_rule_makes_is_unchanged(priced):
    """Fails if a design the stock rule prices is routed through the lowered grid or stamped."""
    policy, coherent = priced
    design = {"step2": _step("1e-3")}
    stock = rq.project(policy, coherent, design)
    via = pg.priced(rq.project, policy, coherent, design)
    assert json.dumps(via, sort_keys=True, default=str) == json.dumps(stock, sort_keys=True, default=str)
    assert via["phaseSteps"]["steps"]["step2"]["grid"]["W"] == [32, 64] and pg.edge_of(via) == 32
    assert via["ruleSha256"] == rq.rule_fingerprint()


@pytest.mark.slow
def test_a_step_refused_on_its_upper_edge_stays_refused_with_the_stock_text(priced):
    """Fails if the upper edge is lifted or its refusal text replaced: a 1e-12 allowance fits no W of the grid."""
    policy, coherent = priced
    with pytest.raises(rq.ReadoutQftRefused, match="no gradient width .* allowance is too small"):
        pg.priced(rq.project, policy, coherent, {"step2": _step("1e-12")})
    assert po.W_RANGE == (32, 64)
