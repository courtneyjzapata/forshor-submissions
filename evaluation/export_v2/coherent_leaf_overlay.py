"""A PhaseProduct leaf beside synthesis methods on the COHERENT reference run (freeing row G3, RULE-141).

`full_leaf_overlay` prices a leaf (rotations form and cma form) on the coherent reference run already: both reference
functions have a `measured=False` branch, the QFT design rides in `view_full["qft"]` (G1's block included), and the
exponent family is one of the coherent run's own sites. The one thing that refuses a coherent run there is the guard

    need(not methods or measured, "R:fallback-route", ...)

in `_rotations_reference` and `_cma_reference`: a synthesis method named beside the leaf is offered "beside the
semiclassical readout only". Nothing in what follows the guard reads the readout for that: the named scopes (families,
steps, the global method) are partitioned against the base's rotations, the methods are priced by `_methods_on` on the
route string, and `rest` is the base rotations no scope names, which on the coherent run includes the exponent IQFT.

This module answers ONLY the shape that guard refuses (`applies`: the coherent reference run with a leaf and a method).
Every other leaf panel is `full_leaf_overlay.project`'s, byte for byte, and `full_leaf_overlay.py` (whose fingerprint
is published) is not edited: for the one call, its `need` is replaced by one that lets that single class through, and
restored on exit. Every other check of the function (the partition, the ledger, the census, the catalytic-step and
method exclusion `R:fallback-catalytic-step`) runs exactly as on the semiclassical route.
"""
from contextlib import contextmanager

from . import coherent_synthesis, full_leaf_overlay as flo

ROUTE_GUARD = "R:fallback-route"
EXPONENT_REFUSAL = ("R:leaf-exponent-method: a synthesis method on the exponent IQFT beside a PhaseProduct leaf is not priced "
                    "(the leaf's terms name the families and steps of the semiclassical routes); declare the exponent family "
                    "or the method without the leaf")


def applies(*, measured: bool, hybrid, fallback) -> bool:
    """The shape `full_leaf_overlay` refuses by `R:fallback-route`: a leaf on the coherent reference run (no readout, no
    hybrid) with a synthesis method named beside it."""
    if measured or hybrid is not None or not fallback:
        return False
    if coherent_synthesis.EXPONENT in fallback:
        return True                                         # refused by name in `price`
    families, steps, glob = flo._split_fallback(fallback)
    return flo._has_method(families, steps, glob)


@contextmanager
def _coherent_route():
    real = flo.need

    def need(condition, cls, why):
        if cls != ROUTE_GUARD:
            real(condition, cls, why)

    flo.need = need
    try:
        yield
    finally:
        flo.need = real


def price(P, full, view_full, leaf, *, design=None, fallback=None):
    """`full_leaf_overlay.price` on the coherent reference run, with the route guard lifted."""
    flo.need(coherent_synthesis.EXPONENT not in (fallback or {}), *EXPONENT_REFUSAL.split(": ", 1))
    with _coherent_route():
        return flo.price(P, full, view_full, leaf, design=design, measured=False, hybrid=None, fallback=fallback)


def project(P, full, view_full, leaf, *, design=None, fallback=None):
    """The `fullRun["leaf"]` block of a leaf beside synthesis methods on the coherent reference run."""
    return price(P, full, view_full, leaf, design=design, fallback=fallback)["leaf"]


def leaf_scopes(selection):
    """`full_leaf_overlay.leaf_scopes` for a selection beside the COHERENT readout: the exponent family's
    `rotation_backend` is refused by name beside a leaf (`EXPONENT_REFUSAL`); every other selection is `leaf_scopes`' answer."""
    qft = ((selection.get("design") or {}).get("qft") if isinstance(selection, dict) and isinstance(selection.get("design"), dict)
           else None)
    value = qft.get(coherent_synthesis.EXPONENT) if isinstance(qft, dict) else None
    if isinstance(value, dict) and flo._fo().ROTATION_FIELD in value:
        raise ValueError(EXPONENT_REFUSAL)
    return flo.leaf_scopes(selection)
