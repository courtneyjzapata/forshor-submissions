"""`.catalyticB2` on the PhaseTripleProduct board, priced for publication (rule-freeing row F3).

`primitive_overlay.project` already prices the standalone catalyticB2 primitive on the triple board (its `sides == 3`
branch), as a LOCAL qualification: its `qubits` is the peak of the DIGITAL-leaf layout it models (the leaf holds its
products), while the board's Q is ForShor's sandwich-leaf peak formula, so the two differ by convention alone (policy
265a0f53acbc at n = 2048: 7,614 against the board's 6,342). A published option row states `board Q + the option's extra
qubits`, so this module prices through `primitive_overlay.project` (imported, not copied) and then restates `qubits`:

    qubits = the panel's own Q + the catalyst's resident slots (b - 3)

after proving that, in the standalone layout, the catalyst is the ONLY thing B2 adds to the default circuit's peak (the same
layout evaluated with no resident slot gives the default peak, and the difference is exactly `b - 3`). If that ever stopped
being true the price is refused by name rather than restated. T, the error ledger and the detail are `primitive_overlay`'s,
unchanged: `rankedT` is deterministic. adaptiveB3 stays a local qualification (its T is an expectation, RULE-148).
Fail closed: every refusal is a `ValueError` whose message starts with its class.
"""
from __future__ import annotations

from hashlib import sha256
from pathlib import Path
from typing import Any, Dict, Optional

from . import engine, primitive_overlay

RULE = primitive_overlay.RULE            # the block's `pricingRule` is a pinned literal of the results contract
EPOCH = primitive_overlay.EPOCH


def rule_fingerprint() -> str:
    h = sha256(Path(__file__).read_bytes())
    h.update(b"\0primitive_overlay.py\0")
    h.update((Path(__file__).parent / "primitive_overlay.py").read_bytes())
    return h.hexdigest()


def _refuse(cls: str, why: str):
    raise ValueError(f"{cls}: {why}")


def extra_qubits(policy, view: Dict[str, Any], detail: Dict[str, Any]) -> int:
    """The qubits catalyticB2 adds to the default circuit in the standalone layout: its resident catalyst slots, checked
    against that layout's own peak with and without them (`primitive_overlay._peak`)."""
    from . import pp_provider
    eng = engine.load()
    sched = primitive_overlay._schedule(
        eng, policy if isinstance(policy, pp_provider.PhaseProduct) else policy.with_widths("exact"), view["n"])
    slots = int(detail["residentSlots"])
    if primitive_overlay._peak(sched, slots) - primitive_overlay._peak(sched, 0) != slots:
        _refuse("R:ptp-q-convention", "in the standalone layout the catalyst is not the only qubits B2 adds to the default "
                                      "peak, so the board's Q plus the catalyst slots would not be the option's Q")
    return slots


def project(policy, view: Dict[str, Any], selection: Dict[str, Any], *, preparation: Optional[Dict[str, str]] = None
            ) -> Dict[str, Any]:
    """`primitive_overlay.project`'s block for catalyticB2 on a triple view, with `qubits` the board's Q plus the catalyst's
    resident slots and `ruleSha256` this module's. Refuses (by name) any other primitive and any view that is not a
    triple view."""
    eng = engine.load()
    _backend = selection.get("backend") if isinstance(selection, dict) else None
    if view.get("mode") != eng.tables.TRIPLE:
        _refuse("R:ptp-primitive-route", f"this price is for the PhaseTripleProduct board, not a {view.get('mode')!r} view")
    if _backend != "catalytic-b2":
        _refuse("R:ptp-primitive-route", "only catalyticB2 is published on the PhaseTripleProduct board; adaptiveB3 is a "
                                         "local qualification (its T is an expectation)")
    block = primitive_overlay.project(policy, view, selection, preparation=preparation)
    extra = extra_qubits(policy, view, block["detail"])
    return {**block, "qubits": int(view["qubits"]) + extra, "ruleSha256": rule_fingerprint()}
