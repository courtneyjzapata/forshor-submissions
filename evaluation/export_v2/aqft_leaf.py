"""A rotations PhaseProduct leaf beside forshor_aqft's driver on the REFERENCE multiplication (rule-freeing row C4, RULE-139).

This module grants no publication authority and is NOT an epoch input. It edits no overlay: `aqft_overlay` (the driver block
is the base), `full_leaf_overlay` (its scope helpers and its block builder) and `fallback_overlay` are imported and reused,
never edited, so every price without a driver keeps its bytes.

THE COMPOSITION. The driver block has divided the pool once (its allowance carved, the rest over the driver-patched rotation
total R' at one tolerance eps); a rotations leaf keeps that tolerance, as it does beside every other base (`full_leaf_overlay`:
a channel is synthesised at diamond distance 2 eps, nothing is re-divided):

    tExpected = T_driver + sum over scopes R_scope (rate(method_scope, eps) - tPerRotation) + (prep_new - prep_old)

THE SITES. The leaf takes every PhaseProduct leaf site the driver left alone: the native QFT families no driver role builds
(their twiddle products) and the four steps (the frozen coherent parts; the driver builds Fourier transforms only). A family
a driver role builds is NOT a leaf site: its transforms are the driver's direct controlled phases (the census patch of
`aqft_overlay`), so its rotations are with the rest of the run (the feed-forward phases and those), priced by the global
method. A per-site field still overrides the leaf at its site; a method on a driver-built family is `R:aqft-synthesis`.

Only the rotations form is composed. The cma form and the uniform form (catalyticB2) beside a driver, and a leaf beside a
driver and a full-run QFT design, are refused by name (`R:leaf-aqft`).
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any, Dict

from . import aqft_expected as ae, aqft_overlay, fallback_overlay as fo, full_leaf_overlay as fl

ROUTE = "reference-measured"
RULE = "aqft-rotations-leaf-v1"


def rule_fingerprint() -> str:
    return sha256(Path(__file__).read_bytes()).hexdigest()


def _refuse(why: str):
    raise fl.LeafRefused(f"R:leaf-aqft: {why}")


def project(P, full, view_full, leaf, *, design=None, measured: bool = True, fallback=None) -> Dict[str, Any]:
    """The `fullRun["leaf"]` block of a rotations leaf on the driver-patched reference run (`view_full["aqft"]`)."""
    lf = fl.leaf_of(leaf)
    fl._check(full)
    if lf["form"] != "rotations":
        _refuse(f"a {lf['form']} PhaseProduct leaf beside an approximate-QFT driver on the reference multiplication is not "
                "priced; the rotations leaf is")
    block = view_full.get("aqft")
    if block is None or not measured or block.get("mode") != aqft_overlay.MODE:
        _refuse("a rotations leaf beside the driver is priced on the semiclassical reference run's driver block")
    if design is not None or "design" in block:
        _refuse("a rotations leaf beside a driver and a full-run QFT design is not priced")
    if any(k in view_full for k in ("primitive", "hybrid", "readoutQft", "qft")):
        _refuse("a rotations leaf beside the driver is priced on the driver block alone")
    families_named, steps_named, glob = fl._split_fallback(fallback)
    built = set(ae.driver_families(block))
    ae.check_methods(built, {**families_named, **steps_named, fo.GLOBAL: glob})
    shielded = sorted(f for f in families_named if f in built)         # explicit Ross-Selinger (methods were refused above)
    families_named = {f: m for f, m in families_named.items() if f not in built}
    for role in block["roles"]:                                       # arithmeticCT middles are twiddle products: not priced here
        if block["roles"][role]["choice"] == "arithmeticCT":
            _refuse("a rotations leaf beside an arithmeticCT driver role is not priced: the table's middles are twiddle "
                    "phase products (leaf sites) that the driver block does not separate from its other rotations")
    base = dict(ae.base_of(block), budget={**block["budget"], "allowances": block["budget"]["allowance"]})
    fams = fl._reference_family_rotations(full, {}, True)
    step_rot = fo._step_parts(full)
    scopes: Dict[str, Dict[str, Any]] = {}
    leaf_keys, classes = [], {}
    for f, c in fams.items():
        if f in built:
            continue
        if f in families_named:
            scopes[f] = dict(c, method=families_named[f])
        else:
            scopes[f"qft:{f}"] = dict(c, method=lf["method"])
            leaf_keys.append(f"qft:{f}")
    for s in fl.STEPS:
        if s in steps_named:
            scopes[s] = {"rotations": step_rot[s], "method": steps_named[s], "construction": "coherent part"}
        else:
            scopes[s + ":leaf"] = {"rotations": step_rot[s], "method": lf["method"], "construction": "coherent part"}
            leaf_keys.append(s + ":leaf")
    driver_rot = sum(int(r["rotations"]) * int(r["calls"]) for r in block["roles"].values())
    other = int(full["widths"]["xW"]) - 1 + driver_rot
    for f in shielded:                        # an explicit Ross-Selinger keeps the driver's rotations at the run's rate
        n = ae.family_rotations(block, f)
        scopes[f] = {"rotations": n, "method": fo.DEFAULT, "construction": "driver"}
        other -= n
    fl._rest(scopes, other, glob)
    fl._partition(int(base["rotations"]), scopes, "the driver-patched reference run")
    for k in leaf_keys:
        classes[k.replace(":leaf", "")] = int(scopes[k]["rotations"])
    detail, terms = fl._methods_on(base, scopes, ROUTE, leaf_keys)
    return fl._rotations_block(lf, base, detail, terms, classes, leaf_keys, ROUTE)["leaf"]
