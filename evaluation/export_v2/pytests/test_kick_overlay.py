"""The selective kick's pricer (`export_v2/kick_overlay.py`): the exact per-leaf rule on a constructed instance (non-vacuity), the
declaration reader, and the board instance's numbers as goldens (the census of `scripts/kick_census.py`, reproduced)."""
import json
import math
import os
import sys
from fractions import Fraction
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
sys.path.insert(0, str(HERE.parents[2]))

from export_v2 import kick_overlay as ko  # noqa: E402

EPS0 = 3.736527692332191e-13          # the board's per-rotation tolerance at delta 1e-2 (measured readout)
RATE = 127.80635358350467             # its T per rotation


def shell(lx, lz):                    # a fixed stand-in for the engine's (shell, board) leaf T
    return 1000, 1300


def prep(b, budget):                  # a fixed stand-in for `catalyst_prep_T`
    assert budget >= 0
    return 0.0 if b <= 2 else 1.0 if b == 3 else (b - 3) * 100.0 + 1.0


def brute(tau, lx, lz, cap, eps0, rate):
    """An independent enumeration: for every product bit, the smallest b' <= cap whose grid point is within eps0 (exact Fractions
    for the distance, the closed form 2 sin(pi d) for the deviation)."""
    n, out = lx + lz, []
    for bit in range(n):
        w = -(1 << bit) if bit == n - 1 else (1 << bit)
        t = (Fraction(tau) * w) % 1
        found = None
        if t == 0:
            found = (0, 0.0)
        else:
            for bp in range(1, cap + 1):
                g = Fraction(round(t * (1 << bp)), 1 << bp) % 1
                d = min(abs(t - g), 1 - abs(t - g))
                e = 2 * math.sin(math.pi * float(d))
                if e <= eps0:
                    found = (bp, e)
                    break
        if found is None:
            out.append(None)
        elif found[0] == 0 or 4 * (found[0] - 1) < rate:
            out.append(found)
        else:
            out.append(None)
    return out


# ---------------------------------------------------------------------------------------------------- the declaration
def test_parse_kick_accepts_exactly_the_lean_print():
    assert ko.parse_kick("step4", {"backend": "selective_kick", "max_gradient_bits": 8}) == 8
    for bits in (4, 32):
        assert ko.parse_kick("step2", {"backend": "selective_kick", "max_gradient_bits": bits}) == bits


@pytest.mark.parametrize("step,value,cls", [
    ("step1", {"backend": "selective_kick", "max_gradient_bits": 8}, "R:kick-step"),
    ("step5", {"backend": "selective_kick", "max_gradient_bits": 8}, "R:kick-step"),
    ("step4", {"backend": "selective_kick", "max_gradient_bits": 3}, "R:kick-bits"),
    ("step4", {"backend": "selective_kick", "max_gradient_bits": 33}, "R:kick-bits"),
    ("step4", {"backend": "selective_kick", "max_gradient_bits": True}, "R:kick-bits"),
    ("step4", {"backend": "selective_kick", "max_gradient_bits": 8.0}, "R:kick-bits"),
    ("step4", {"backend": "selective_kick", "max_gradient_bits": "8"}, "R:kick-bits"),
    ("step4", {"backend": "selective_kick"}, "R:kick-malformed"),
    ("step4", {"backend": "selective_kick", "max_gradient_bits": 8, "shell": "signed_product"}, "R:kick-malformed"),
    ("step4", {"backend": "selective_kick", "max_gradient_bits": 8, "max_error": "1e-5"}, "R:kick-malformed"),
    ("step4", "selective_kick", "R:kick-malformed"),
    ("step3", {"backend": "selective_kick", "max_gradient_bits": 8}, "R:kick-malformed"),
])
def test_parse_kick_refuses_by_name(step, value, cls):
    with pytest.raises(ko.KickRefused) as e:
        ko.parse_kick(step, value)
    assert e.value.cls == cls


def test_split_kicks_removes_only_the_kicks():
    sel = ko.selection_of_kicks({"step2": 6, "step4": 8})
    rest, kicks = ko.split_kicks(sel)
    assert kicks == {"step2": 6, "step4": 8}
    assert rest == {"schema": "forshor.full-run-selection/v1", "design": {"schema": "forshor.design-local/v1", "qft": {}}}
    assert sel["design"]["phase_product"]["step2"] == {"backend": "selective_kick", "max_gradient_bits": 6}     # the input is not edited
    mixed = json.loads(json.dumps(sel))
    mixed["design"]["phase_product"]["step1"] = {"backend": "ross_selinger"}
    rest, kicks = ko.split_kicks(mixed)
    assert kicks == {"step2": 6, "step4": 8} and rest["design"]["phase_product"] == {"step1": {"backend": "ross_selinger"}}
    plain = {"schema": "forshor.full-run-selection/v1", "design": {"schema": "forshor.design-local/v1", "qft": {}}}
    assert ko.split_kicks(plain) == (plain, {}) and ko.split_kicks(None) == (None, {})
    assert ko.kicks_of_document({"submitted_full_run": sel}) == {"step2": 6, "step4": 8} and ko.kicks_of_document({}) == {}


def test_a_kick_with_a_wrong_shape_is_refused_by_split_not_dropped():
    sel = ko.selection_of_kicks({"step4": 8})
    sel["design"]["phase_product"]["step4"]["max_gradient_bits"] = 99
    with pytest.raises(ko.KickRefused):
        ko.split_kicks(sel)


# ---------------------------------------------------------------------------------------------------- the per-leaf rule
def test_kick_t_is_the_engines_and_count():
    assert [ko.kick_t(b) for b in (0, 1, 2, 8, 32)] == [0, 0, 4, 28, 124]


def test_the_engines_ctrl_add_const_ands_agrees_with_kick_t():
    from export_v2 import engine
    engine.load()
    from l2q_full.catalysis.catalyst import ctrl_add_const_ands
    for b in range(1, 33):
        assert 4 * ctrl_add_const_ands(b, 1) == ko.kick_t(b)
    assert ctrl_add_const_ands(8, 0) == 0


def test_constructed_exact_short_turns_are_kicked_with_a_nonzero_saving():
    """A 3 x 3 leaf at tau = 5 / 1024: the bit turns are 5 / 1024, 5 / 512, 5 / 256, 5 / 128, 5 / 64, 27 / 32 (resolutions 10 .. 5). With
    maxGradientBits 8 the four of resolution <= 8 are exact kicks (4 (s - 1) T each), the other two keep their rotation."""
    tau = Fraction(5, 1024)
    cl = ko.classify_leaf(tau, 3, 3, 8, EPS0, RATE)
    assert sorted(cl["kicks"]) == [(5, 0.0), (6, 0.0), (7, 0.0), (8, 0.0)]
    assert (cl["identity"], cl["exact"], cl["near"], cl["keep"]) == (0, 4, 0, 2) and cl["deviation"] == 0.0 and cl["maxBits"] == 8
    assert [b if b is None else b[0] for b in brute(tau, 3, 3, 8, EPS0, RATE)] == [None, None, 8, 7, 6, 5]
    steps = {"step4": {"cap": 8, "calls": 10, "leaves": [(tau, 3, 3, 7)]}}
    p = ko.price_steps(steps, eps0=EPS0, rate=RATE, rotations=10 ** 6, shell_costs=shell, prep_T=prep)
    kicks_per_leaf, leaves = 4, 7 * 10
    assert p["kicks"] == kicks_per_leaf * leaves == 280 and p["exactShortTurns"] == 280 and p["nearGridKicks"] == 0
    assert p["kickT"] == leaves * (28 + 24 + 20 + 16) == 6160
    assert p["kickingLeaves"] == leaves and p["shellDeltaT"] == leaves * (1000 - 1300) == -21000
    assert p["gradientBits"] == 8 and p["prepT"] == 5 * 100 + 1 and p["deviation"] == 0.0
    assert p["freedAllowance"] == 280 * EPS0 and p["prepBudget"] == p["freedAllowance"]
    assert p["rotationSavedT"] == 280 * RATE and p["rotationsKept"] == 10 ** 6 - 280
    assert p["deltaT"] == -280 * RATE + 6160 + 501 - 21000
    assert p["deltaT"] < 0                       # a nonzero saving: the pricer is exercised
    assert p["leafCharge"] == {"step4": (6, 3)}


def test_the_identity_turn_costs_nothing_and_needs_no_gradient():
    p = ko.price_steps({"step2": {"cap": 4, "calls": 3, "leaves": [(Fraction(0), 4, 4, 2)]}}, eps0=EPS0, rate=RATE, rotations=1000,
                       shell_costs=shell, prep_T=prep)
    assert p["identityTurns"] == 8 * 2 * 3 and p["kicks"] == 0 and p["gradientBits"] == 0 and p["prepT"] == 0.0
    assert p["kickingLeaves"] == 0 and p["shellDeltaT"] == 0 and p["kickT"] == 0
    assert p["deltaT"] == -p["rotationsSaved"] * RATE == -48 * RATE and p["leafCharge"] == {}


def test_a_near_grid_turn_pays_its_deviation_out_of_its_allowance():
    # tau = 1/8 + d with d inside the allowance: the 3-bit... a kick at b' = 3 (resolution 3 grid point), deviation 2 sin(pi d)
    d = Fraction(1, 10 ** 14)                     # 1e-14 turns: 2 sin(pi d) = 6.28e-14 < EPS0
    tau = Fraction(1, 8) + d
    cl = ko.classify_leaf(tau, 1, 1, 8, EPS0, RATE)
    near = [k for k in cl["kicks"] if k[1] > 0]
    assert near and near[0][0] == 3 and 0 < near[0][1] <= EPS0
    assert abs(near[0][1] - 2 * math.sin(math.pi * 1e-14)) < 1e-26
    too_far = Fraction(1, 8) + Fraction(1, 10 ** 12)          # 6.3e-12 > EPS0: keeps its rotation
    assert not [k for k in ko.classify_leaf(too_far, 1, 1, 8, EPS0, RATE)["kicks"] if k[0] == 3]
    p = ko.price_steps({"step4": {"cap": 8, "calls": 1, "leaves": [(tau, 1, 1, 1)]}}, eps0=EPS0, rate=RATE, rotations=100,
                       shell_costs=shell, prep_T=prep)
    assert p["nearGridKicks"] >= 1 and p["freedAllowance"] == pytest.approx(p["kicks"] * EPS0 - p["deviation"], rel=1e-12)
    assert 0 < p["deviation"] <= p["kicks"] * EPS0 and p["freedAllowance"] > 0


def test_the_pricer_agrees_with_an_independent_enumeration_on_many_constructed_leaves():
    import random
    rng = random.Random(7)
    for _ in range(60):
        lx, lz = rng.randint(1, 5), rng.randint(1, 5)
        s = rng.randint(3, 14)
        tau = Fraction(rng.randrange(1 << s), 1 << s)
        cap = rng.randint(4, 32)
        cl = ko.classify_leaf(tau, lx, lz, cap, EPS0, RATE)
        got = sorted((b for b, _ in cl["kicks"]))
        want = sorted(b[0] for b in brute(tau, lx, lz, cap, EPS0, RATE) if b is not None and b[0] > 0)
        assert got == want, (tau, lx, lz, cap)
        ident = sum(1 for b in brute(tau, lx, lz, cap, EPS0, RATE) if b is not None and b[0] == 0)
        assert cl["identity"] == ident


def test_a_kick_that_does_not_beat_the_rotation_is_not_taken():
    tau = Fraction(1, 1 << 12)                     # bit 11 of a 6-bit leaf is out of range; use a wide leaf
    cl_cheap = ko.classify_leaf(Fraction(5, 1024), 3, 3, 8, EPS0, rate=29.0)         # 4 (8 - 1) = 28 < 29: kicked
    cl_dear = ko.classify_leaf(Fraction(5, 1024), 3, 3, 8, EPS0, rate=28.0)          # 28 < 28 is false: kept
    assert any(b == 8 for b, _ in cl_cheap["kicks"]) and not any(b == 8 for b, _ in cl_dear["kicks"])
    assert tau  # (silences the unused name)


def test_a_non_dyadic_turn_is_never_exact_and_is_classified_without_error():
    tau = Fraction(1, 3)                           # turns 1/3 * 2^i mod 1 are 1/3 or 2/3: never within EPS0 of a short dyadic point
    cl = ko.classify_leaf(tau, 2, 2, 32, EPS0, RATE)
    assert cl["kicks"] == [] and cl["keep"] == 4


def test_the_ledger_is_an_equality_and_a_kick_with_no_budget_left_is_refused():
    tau = Fraction(5, 1024)
    steps = {"step4": {"cap": 8, "calls": 2, "leaves": [(tau, 3, 3, 1)]}}
    p = ko.price_steps(steps, eps0=EPS0, rate=RATE, rotations=1000, shell_costs=shell, prep_T=prep)
    pool = 1000 * EPS0
    assert p["deviation"] + p["prepBudget"] + p["rotationsKept"] * EPS0 == pytest.approx(pool, rel=1e-12)
    # a leaf whose every kick sits exactly at its allowance leaves no budget for the preparation: refused, never priced
    real = ko.classify_leaf
    ko.classify_leaf = lambda *a: {"identity": 0, "exact": 0, "near": 1, "keep": 0, "kicks": [(8, EPS0)], "maxBits": 8, "deviation": EPS0}
    try:
        with pytest.raises(ko.KickRefused) as e:
            ko.price_steps({"step4": {"cap": 8, "calls": 1, "leaves": [(tau, 3, 3, 1)]}}, eps0=EPS0, rate=RATE, rotations=100,
                           shell_costs=shell, prep_T=prep)
        assert e.value.cls == "R:kick-ledger"
    finally:
        ko.classify_leaf = real


def test_no_kick_is_the_plain_price():
    """When no turn qualifies the price reduces to the plain one: no saving, no gradient, no shell, no preparation."""
    steps = {"step2": {"cap": 32, "calls": 5, "leaves": [(Fraction(1, (1 << 40) + 1) * 3, 4, 4, 9)]}}
    p = ko.price_steps(steps, eps0=EPS0, rate=RATE, rotations=10 ** 5, shell_costs=shell, prep_T=prep)
    assert p["kicks"] == p["identityTurns"] == p["kickingLeaves"] == 0 and p["gradientBits"] == 0
    assert p["deltaT"] == 0 and p["prepT"] == 0.0 and p["rotationsKept"] == 10 ** 5


def test_the_rule_fingerprint_covers_this_module_and_the_catalytic_steps():
    import hashlib
    from export_v2 import phase_overlay
    h = hashlib.sha256(Path(ko.__file__).read_bytes())
    h.update(b"\0phase_overlay\0")
    h.update(phase_overlay.rule_fingerprint().encode())
    assert ko.rule_fingerprint() == h.hexdigest()


# ---------------------------------------------------------------------------------------------------- the board instance
BOARD = HERE / "data" / "readout_submitted_931bbf1.json.gz"


@pytest.fixture(scope="module")
def board():
    import gzip
    from export_v2 import engine, pricing
    import intake_v2
    doc = json.loads(gzip.decompress(BOARD.read_bytes()))["document"]
    eng = engine.load()
    policy = intake_v2.policy_from_document(eng, doc)
    P = policy.with_widths("exact")
    full = eng.fullalg.price_full(P, 2048, 1e-2, detail=True)
    views = pricing.price_views(policy, "kick", "1e-2", ["full"], measured=True)
    return policy, P, full, views["full"]["full"]


@pytest.mark.slow
def test_the_board_instance_has_no_exact_short_turn_and_the_kick_is_chance_near_grid_hits_only(board):
    """GOLDEN (the census, `scripts/kick_census.py`): zero identity and zero exact short turns on Steps 2 and 4; the kicks are chance
    coincidences within eps0 of a 32-bit grid point (59 and 114 per call), and maxGradientBits 8 takes none."""
    policy, P, full, vf = board
    base = vf["readout"]
    none = ko.price_full(P, full, vf, {"step4": 8}, measured=True)
    assert none["params"]["kicks"] == 0 and none["params"]["deltaT"] == 0 and none["params"]["gradientQubits"] == 0
    assert none["rankedT"] == base["T"] and none["qubits"] == base["qubits"]            # the plain price, byte for byte
    assert none["steps"]["step4"]["minResolution"] == 839 and none["steps"]["step4"]["exactShortTurns"] == 0
    blk = ko.price_full(P, full, vf, {"step2": 32, "step4": 32}, measured=True)
    p = blk["params"]
    assert p["identityTurns"] == 0 and p["exactShortTurns"] == 0
    assert blk["steps"]["step2"]["nearGridKicks"] == 59 * 4095 and blk["steps"]["step4"]["nearGridKicks"] == 114 * 8190
    assert blk["steps"]["step2"]["minResolution"] == 3184 and blk["steps"]["step4"]["minResolution"] == 839
    assert p["kicks"] == 1175265 and p["kickingLeaves"] == 642915 and p["gradientBits"] == 32
    strict = -p["rotationSavedT"] + p["kickT"]
    assert abs(strict + 9.85e6) < 0.01e6                      # the census's 9.85e6 T strict saving
    assert p["shellDeltaT"] == -159442920 and abs(p["deltaT"] / base["T"] + 4.66e-5) < 0.01e-5       # 0.0047 % with the shell
    assert p["gradientQubits"] == 32 and blk["qubits"] == base["qubits"] + 32 + p["peakExtraQubits"]
    assert blk["ledger"]["spent"] == pytest.approx(blk["ledger"]["pool"], rel=1e-12)


@pytest.mark.slow
def test_a_kick_panel_ranks_through_the_results_mapping(board):
    from export_v2 import mapping, pricing
    policy, P, full, vf = board
    views = pricing.price_views(policy, "kick", "1e-2", ["full"], measured=True, kick={"step4": 32})
    f = views["full"]["full"]
    ranked = mapping.ranked_price_of(f)
    assert ranked["T"] == f["kick"]["rankedT"] < f["readout"]["T"] and ranked["qubits"] == f["kick"]["qubits"]
    assert "kick" in mapping.DESIGN_BLOCKS and not mapping.reference_circuit_priced(f)
    plain = pricing.price_views(policy, "kick", "1e-2", ["full"], measured=True)["full"]["full"]
    assert "kick" not in plain and mapping.ranked_price_of(plain)["T"] == plain["readout"]["T"]
