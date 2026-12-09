"""The catalytic phase-product steps' W grid, extended on its LOWER side (rows RULE-108 / RULE-143, lower edge only).

This module does not grant publication authority, and it is NOT an epoch input (it lives in `export_v2` for the reason
`qft_overlay` does). It edits no other module: `phase_overlay`, `readout_qft_overlay` and `full_leaf_overlay` are
imported and called, never edited, so every price they make today keeps its bytes and its `rule_fingerprint()`.

THE REFUSAL IT LIFTS
-----------------------------------------------------------------------------------------------------
A catalytic step chooses its gradient width W and guard G as the lexicographic minimum of (sum Ands, W, G) over the grid
W in [32, 64], G in [n_max - 12, n_max] within its allowance (`phase_overlay.CHOICE_RULE`), and refuses by name a minimum
on the grid's edge ("grid edge; reported, not priced"). The edge W = 32 is a computation limit, not a soundness one: a
census of few leaf occurrences (a small `max_leaf_bits` cutoff) already fits its allowance with a narrower constant, and
refusing it prices nothing. Nothing in the construction limits W from below except the catalyst itself, which is prepared
with W - 3 rotations, so the floor is W = 4 (`EDGE_FLOOR`, the same floor the PhaseProduct board's grid has).

THE RULE
-----------------------------------------------------------------------------------------------------
`priced(fn, ...)` calls the stock pricer first. Only when it raises the lower-W-edge refusal of the step grid (message
class "grid edge; reported, not priced", on a grid W in [32, 64], with the cheapest W = 32) the whole call is made again
with the grid W in [EDGE_FLOOR, 64]: the same G ranges, the same upper edge, the same rule texts with `[32, 64]` replaced
by `[EDGE_FLOOR, 64]` (the texts the panel publishes, which the site reads as the edge). Every other refusal, and every
price the stock rule makes, is untouched: a design is routed here only if it is refused today. A minimum on the lowered
grid's own edge is refused by name again.

  * ONE EDGE PER BLOCK. A panel's phase block states one edge in its rule texts and every step's grid starts there, so the
    retry re-prices EVERY step of the call at the lowered edge, not only the refused one.
  * THE UPPER EDGE STAYS 64. `f_top = max(W + G) + 1` fixes the turn word Z, the Merkle roots and `turnBits`; lowering W
    adds only smaller F = W + G values, so those digests of a published step cannot move (raising W would change all).
  * THE OPTIMUM IS THE WIDE GRID'S. The cost is monotone in W (Ands rise with W, error falls), so the lexicographic minimum
    over [EDGE_FLOOR, 64] is the minimum over [32, 64] whenever that one is interior; the retry only ever runs where it
    was not.

HOW. The stock functions read `W_RANGE` and the rule texts as module globals at call time, so the retry sets them for the
duration of one call (`lowered_edge`, under a lock, restored in a `finally`) and calls the stock function. The phase cache
keys its entries by the grid, so a lowered grid never reads a stock entry. A priced result that carries a `phaseSteps`
block is stamped with this module's `ruleSha256` (the stock overlay's bytes are unchanged, so without the stamp a
lowered-edge price could not be told from a stock one by its hash).
"""
from __future__ import annotations

import contextlib
import re
import threading
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable, Dict, Iterator, Optional

from . import phase_overlay as po

RULE = "phase-grid-lower-edge-v1"
#: The smallest W a step may name: the catalyst is prepared with W - 3 rotations (`qft_overlay.B_MIN`'s neighbour; the
#: PhaseProduct board's grid starts here too).
EDGE_FLOOR = 4
EDGE_UPPER = po.W_RANGE[1]
STOCK_EDGE = po.W_RANGE[0]
#: The three texts a panel publishes that state the range (the site reads the edge from them).
_RULE_TEXTS = ("CHOICE_RULE", "SHAPE_GRID_RULE", "SHAPE_CHOICE_RULE")
_STOCK_RANGE = f"[{STOCK_EDGE}, {EDGE_UPPER}]"

REFUSAL = "grid edge; reported, not priced"
#: The step grid's lower-edge refusal: the stock grid, and the refused W is its lower edge. `_choose` words it
#: `(W, G) = (32, g)`, the per-shape rule `cheapest W = 32`; a G edge (`guard G = ..`) and an upper W edge never match.
_LOWER_EDGE = re.compile(rf"(?:\(W, G\) = \({STOCK_EDGE}, \d+\)|cheapest W = {STOCK_EDGE} within).*?grid W in "
                         rf"{re.escape(_STOCK_RANGE)}", re.S)
_LOCK = threading.RLock()


def rule_fingerprint() -> str:
    """This rule's identity: these bytes and the phase overlay's (which hashes the enumeration, the CMA leaf and the leaf
    census)."""
    h = sha256(Path(__file__).read_bytes())
    h.update(b"\0phase_overlay\0")
    h.update(po.rule_fingerprint().encode())
    return h.hexdigest()


def is_lower_edge_refusal(error: BaseException) -> bool:
    """Whether `error` is the stock step grid refusing a minimum on its lower W edge (and nothing else)."""
    text = str(error)
    return REFUSAL in text and _LOWER_EDGE.search(text) is not None


@contextlib.contextmanager
def lowered_edge(edge: int = EDGE_FLOOR) -> Iterator[int]:
    """The stock phase overlay with its W grid starting at `edge` (EDGE_FLOOR <= edge < 32) and the three range texts
    stating it, for the duration of one call. Process-global, hence serialised by a lock and restored on every exit."""
    if not (isinstance(edge, int) and not isinstance(edge, bool) and EDGE_FLOOR <= edge < STOCK_EDGE):
        raise ValueError(f"a lowered W edge is an integer in [{EDGE_FLOOR}, {STOCK_EDGE - 1}], not {edge!r}")
    with _LOCK:
        saved = {"W_RANGE": po.W_RANGE, **{n: getattr(po, n) for n in _RULE_TEXTS}}
        try:
            po.W_RANGE = (edge, EDGE_UPPER)
            for name in _RULE_TEXTS:
                text = saved[name]
                if _STOCK_RANGE not in text:
                    raise RuntimeError(f"phase_overlay.{name} no longer states the grid {_STOCK_RANGE}")
                setattr(po, name, text.replace(_STOCK_RANGE, f"[{edge}, {EDGE_UPPER}]"))
            yield edge
        finally:
            for name, value in saved.items():
                setattr(po, name, value)


def _stamp(node: Any) -> int:
    """Stamp every phase block (`phaseSteps`: its `rule` is the phase rule) of a priced result with this module's
    fingerprint, in place. Returns how many were stamped."""
    n = 0
    if isinstance(node, dict):
        if node.get("rule") == po.RULE_PHASE and "ruleSha256" in node and "steps" in node:
            node["ruleSha256"] = rule_fingerprint()
            n += 1
        for v in node.values():
            n += _stamp(v)
    elif isinstance(node, (list, tuple)):
        for v in node:
            n += _stamp(v)
    return n


def priced(fn: Callable[..., Any], *args: Any, **kwargs: Any) -> Any:
    """`fn(*args, **kwargs)` (a stock pricer: `readout_qft_overlay.project`, `full_leaf_overlay.project`), and, only if it
    refuses a minimum on the step grid's lower W edge, the same call on the grid W in [EDGE_FLOOR, 64]. The result of the
    retry is stamped (`_stamp`) and, for a block carrying its own `ruleSha256`, so is that block's top level. Any other
    refusal, or a refusal of the retry, propagates (the retry's own, which names the lowered grid)."""
    try:
        return fn(*args, **kwargs)
    except ValueError as first:
        if not is_lower_edge_refusal(first):
            raise
    with lowered_edge():
        result = fn(*args, **kwargs)
    stamped = _stamp(result)
    if stamped and isinstance(result, dict) and "ruleSha256" in result and "pricingRule" in result:
        result["ruleSha256"] = rule_fingerprint()
    return result


def edge_of(result: Dict[str, Any]) -> Optional[int]:
    """The lower W edge a priced result's phase block states (None: no phase block)."""
    found = []

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            if node.get("rule") == po.RULE_PHASE and "choiceRule" in node:
                m = re.search(r"W in \[(\d+), \d+\]", node["choiceRule"])
                found.append(int(m[1]) if m else None)
            for v in node.values():
                walk(v)
        elif isinstance(node, (list, tuple)):
            for v in node:
                walk(v)

    walk(result)
    return found[0] if found else None
