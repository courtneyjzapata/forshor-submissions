"""`submittedPrimitive := .catalyticB2` beside forshor_aqft's driver on the REFERENCE multiplication (rule-freeing row C5, RULE-130).

This module grants no publication authority and is NOT an epoch input. It edits no overlay: `aqft_overlay` (the driver's
census patch, allowance and site terms), `full_board_primitive` (B2's division of the pool, gradient and per-site T) and
`qft_overlay` (the live-qubit timeline) are imported and reused, never edited.

THE COMPOSITION (one census, one division of the pool, one gradient). `aqft_overlay.project` has patched the measured census
(each approximated role's `PolicyQFT(w)` replaced at all its calls by direct controlled phases) and carved the driver's
allowance. B2 then takes every PhaseProduct-leaf rotation the driver left alone, exactly as `full_board_primitive` names them:

  SITES      the Step 1/2/4/5 product parts and every native QFT part NOT built by a driver role. A driver-built family is
             not a site: its transforms are the driver's direct controlled phases (the census patch), so their rotations
             stay Ross-Selinger at the run's rate, with the feed-forward phases. The census must partition (checked):
             rs = sites-free rotations = (rounds - 1) + the driver's own rotations.
  POOL       claimed = the driver's allowance; `full_board_primitive.divide` carves prep and B2's share and divides the rest
             over the Ross-Selinger rotations (b_f = 0: no catalytic family).
  GRADIENT   one register of b2 - 3 qubits, prepared once (`divide`).
  TIMELINE   the driver's sites hold their own term (`aqft_overlay`: one And temporary for a direct-phase site, the table's
             peak for arithmeticCT) in place of the native one; every other timeline site that holds a B2 site is charged
             B2's b2 - 3 carries (an upper bound, `full_board_primitive`'s rule).

T = TBase' + S (AND_T (b2 - 3) + 1) + R_rs ts_per_rotation_eps(eps) + catalyst_prep_T, TBase' the driver's census. A synthesis
method beside driver and B2, a full-run QFT design beside them, and the coherent run are refused by name.
"""
from __future__ import annotations

from fractions import Fraction
from hashlib import sha256
from pathlib import Path
from typing import Any, Dict

from . import aqft_expected as ae, aqft_overlay, engine, full_board_primitive as fbp, pp_provider, qft_overlay

RULE = "full-board-primitive-b2-aqft-v1"
MODE = "full-board-primitive-aqft-reference-measured"
REFUSAL = "R:exclusive"


def rule_fingerprint() -> str:
    return sha256(Path(__file__).read_bytes()).hexdigest()


def project(policy, coherent, aqft_block, selection, *, design=None, fallback=None) -> Dict[str, Any]:
    """catalyticB2 on the driver-patched semiclassical reference run; `aqft_block` is `aqft_overlay.project`'s result."""
    fa = engine.load().fullalg
    fbp._check(fa, coherent)
    primitive = fbp.primitive_of(selection)
    if aqft_block.get("mode") != aqft_overlay.MODE:
        fbp.refuse(REFUSAL, "catalyticB2 beside the driver is priced on the semiclassical reference run only")
    if design is not None or "design" in aqft_block:
        fbp.refuse(REFUSAL, "catalyticB2 beside a driver and a full-run QFT design is not priced")
    if fallback:
        fbp.refuse(ae.BLOCKED, "a synthesis method beside a driver and catalyticB2 is not priced")
    roles = aqft_block["roles"]
    if any(r["choice"] == "arithmeticCT" for r in roles.values()):
        fbp.refuse(REFUSAL, "catalyticB2 beside an arithmeticCT driver role is not priced: the table's middles are twiddle "
                            "phase products (B2 sites) that the driver block does not separate from its other rotations")
    built = {aqft_overlay.ROLE_FAMILY[r] for r in roles}
    built_widths = {int(qft_overlay.FAMILY_WIDTH[f](coherent["widths"])) for f in built}
    rounds = int(aqft_block["rounds"])
    base, rotations, peak_extra = int(aqft_block["TBase"]), int(aqft_block["rotations"]), int(aqft_block["peakExtra"])
    sites, rows = 0, []
    for p in coherent["parts"]:
        native_qft = p["site"] == "qft" and int(p["xw"]) not in built_widths and int(p["xw"]) != rounds
        if p["site"] in fbp.REFERENCE_PP_SITES or native_qft:
            sites += int(p["rotations"])
            rows.append({"part": p["part"], "site": p["site"], "xw": p["xw"], "count": p["count"],
                         "b2Sites": int(p["rotations"])})
    rs = rotations - sites
    driver_rot = sum(int(r["rotations"]) * int(r["calls"]) for r in roles.values())
    fbp.need(rs == rounds - 1 + driver_rot, "R:primitive-sites",
             f"the census's Ross-Selinger remainder {rs} is not the feed-forward and driver rotations {rounds - 1 + driver_rot}")
    claimed = Fraction(aqft_block["budget"]["allowance"])
    d = fbp.divide(coherent["delta"], sites=sites, rs_rotations=rs, claimed=claimed, b_f=0)
    T = base + sites * d["perSiteT"] + rs * d["rate"] + d["prepT"]

    lp = pp_provider.of(policy)
    native = qft_overlay._site_extras(fa, policy, coherent, True)
    fbp.need(max(native.values()) == peak_extra, "R:qubits",
             "the live-qubit timeline does not reproduce the run's peak extra")
    terms = dict(native)
    for role, r in roles.items():
        f = aqft_overlay.ROLE_FAMILY[role]
        terms[f] = (aqft_overlay.comparator_overlay.hc.approx_qft_peak(lp, int(r["width"]), int(r["t"]))
                    if r["choice"] == "arithmeticCT" else 1)
    bearing = [k for k in terms if k in fbp.REFERENCE_PP_PHASES or (isinstance(k, str) and k not in built)]
    with_carries = {k: terms[k] + (d["carries"] if k in bearing else 0) for k in terms}
    new_peak = max(with_carries.values())
    extra = max(0, new_peak - peak_extra)
    qubits = int(aqft_block["readoutQubits"]) + d["registerQubits"] + extra
    return {
        "mode": MODE, "pricingRule": RULE, "ruleSha256": rule_fingerprint(),
        "componentRules": {"driver": aqft_overlay.rule_fingerprint(), "primitive": fbp.rule_fingerprint()},
        "epoch": fbp.EPOCH, "primitive": primitive, "backend": selection["backend"], "board": "full",
        "tKind": "deterministic", "rankedTKind": "deterministic", "T": T, "rankedT": T, "tDeterministic": T,
        "TBase": base, "rotations": rotations, "b2Sites": sites, "b2SiteT": d["perSiteT"], "b2T": sites * d["perSiteT"],
        "rsRotations": rs, "tPerRotation": d["rate"], "eps": d["eps"], "siteRule": fbp.SITE_RULE, "sites": rows,
        "families": {}, "substituted": [], "driverFamilies": sorted(built), "keptScopes": [],
        "catalyst": fbp._catalyst_json(d, 0, ["b2"]),
        "budget": fbp._budget_json(d, {"driverAllowance": str(claimed)}),
        "timeline": {"native": {str(k): v for k, v in native.items()}, "withB2": {str(k): v for k, v in with_carries.items()},
                     "b2Bearing": [str(k) for k in bearing], "peakExtra": peak_extra, "newPeakExtra": new_peak},
        "workspaceQubits": extra, "catalystQubits": d["registerQubits"], "qubits": qubits, "qubitRule": fbp.QUBIT_RULE,
        "tNote": "T = TBase + b2Sites * b2SiteT + rsRotations * tPerRotation + catalyst.prepT, TBase the driver's census",
    }
