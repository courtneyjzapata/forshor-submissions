"""Synthesis methods (the expected price) beside forshor_aqft's driver on the REFERENCE multiplication (rule-freeing row C4).

This module grants no publication authority and is NOT an epoch input. It edits no overlay: `aqft_overlay` (the driver's
census patch and pool division), `fallback_overlay` (the methods, their laws, the site census and the expected-T terms)
and `expected_t` (the shared composer) are imported and reused, never edited.

THE COMPOSITION
-----------------------------------------------------------------------------------------------------
`aqft_overlay.project` has divided the synthesis pool ONCE (the driver's allowance carved, the rest over the driver-patched
rotation total R' at one tolerance eps). A synthesis method keeps that tolerance (`fallback_overlay`'s rule: a channel is
synthesised at diamond distance 2 eps, so the error ledger is unchanged and nothing is re-divided), so the expected price
is the driver block as the base:

  tExpected = T_driver + sum over sites R_site (rate(method_site, eps) - tPerRotation) + (prep_new - prep_old)

R_site is read off the driver-patched census: a Step's coherent part (the driver builds Fourier transforms only, so the four
phase-product steps keep their native rotations), a family the driver does not build, and for the global method every other
rotation (the driver's own direct controlled phases, the feed-forward phases, a catalyst's preparation rotations).

THE ONE REFUSAL. A method on the rotation field of a family a driver role builds (`work`, `data`, `scratch` for the roles
`work`, `dataCarry`, `scratch`) names rotations the driver has replaced, and is refused by name (`R:aqft-synthesis`, Lean's
`Shor.OptIn.aqftSynthesis`). A global method, a Step method and a method on another family are priced. An explicit
Ross-Selinger on a driver-role family keeps that family's (driver) rotations at the run's rate, shielded from a global method.

Beside the semiclassical readout at `mapping.DESIGN_DELTA` only (as every synthesis method is). A full-run QFT design beside
the driver (`aqft_overlay` item 6) is composed too: the base is the joint block, its families and catalyst the design's.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Tuple

from . import aqft_overlay, expected_t, fallback_overlay as fo

ROUTE = "reference-measured"
RULE = "aqft-expected-v1"
BLOCKED = "R:aqft-synthesis"


class AqftExpectedRefused(ValueError):
    """A driver-with-method request this composer will not price; message starts with its `R:` class."""


def rule_fingerprint() -> str:
    return sha256(Path(__file__).read_bytes()).hexdigest()


def driver_families(block) -> Tuple[str, ...]:
    """The QFT families the driver's roles build (`aqft_overlay.ROLE_FAMILY`), from a priced driver block's role rows."""
    roles = block["roles"]                      # `project`'s {role: row}, or a panel block's [{role, ...}]
    return tuple(sorted({aqft_overlay.ROLE_FAMILY[r["role"] if isinstance(r, dict) and "role" in r else r]
                         for r in (roles if isinstance(roles, dict) else roles)}))


def check_methods(families, rotations) -> None:
    """Refuse a method on a family the driver builds. `rotations` is `split_rotations`' `{site: method}`."""
    taken = sorted(f for f in families if rotations.get(f, fo.DEFAULT) != fo.DEFAULT)
    if taken:
        raise AqftExpectedRefused(
            f"{BLOCKED}: an approximate-QFT driver beside a synthesis method on {taken}: the driver replaces those "
            "families' transforms, so their rotation field names rotations the run no longer has; a global method, a "
            "step method or a method on a family the driver does not build is priced")


def family_rotations(block, family) -> int:
    """The rotations the driver's roles on `family` leave in the census (`rotations` per call times `calls`)."""
    return sum(int(r["rotations"]) * int(r["calls"]) for role, r in block["roles"].items()
               if aqft_overlay.ROLE_FAMILY[role] == family)


def base_of(block) -> Dict[str, Any]:
    """The driver block as `fallback_overlay.project`'s base: T, rotations, rate, eps, qubits, the synthesis budget and (with a
    full-run design) the design's families and catalyst."""
    design = block.get("design") or {}
    return {"T": block["T"], "rotations": block["rotations"], "tPerRotation": block["tPerRotation"], "eps": block["eps"],
            "qubits": block["qubits"], "mode": block["mode"], "budget": block["budget"],
            **({"families": design["families"], "catalyst": design["catalyst"]} if design else {})}


def priced_of(policy, coherent, view_full, rotations) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """(`fullRun.expected`, `fullRun.synthesis`) for a reference run whose driver block is `view_full["aqft"]`."""
    block = view_full.get("aqft")
    if block is None or block.get("mode") != aqft_overlay.MODE:
        raise AqftExpectedRefused("R:fallback-route: a synthesis method beside a driver is priced on the semiclassical "
                                  "reference run's driver block")
    check_methods(driver_families(block), rotations)
    built = driver_families(block)
    named = {k: v for k, v in rotations.items() if k not in built}
    base = base_of(block)
    sites = fo.sites_of(coherent, base, named, route=ROUTE)
    # An explicit Ross-Selinger on a driver-built family keeps that family's rotations (the driver's own) at the run's
    # rate: it shields them from the global method, as an explicit default shields a native family without a driver.
    for family in built:
        if family in rotations:                # a method here was refused above, so it is the explicit default
            n = family_rotations(block, family)
            sites[family] = {"rotations": n, "method": fo.DEFAULT, "construction": "driver"}
            if fo.REST in sites:
                sites[fo.REST]["rotations"] -= n
    detail = fo.project(base, sites, route=ROUTE)
    out = expected_t.compose({"T": base["T"], "qubits": base["qubits"]}, fo.terms(detail))
    if not (abs(out["T"] - detail["tExpected"]) <= 1e-9 * detail["tExpected"] and out["qubits"] == detail["qubits"]):
        raise AqftExpectedRefused("R:fallback-census: the published terms do not reproduce the priced expected T")
    return out, fo.synthesis_of(detail, rotations)
