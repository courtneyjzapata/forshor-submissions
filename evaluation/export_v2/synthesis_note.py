"""A note on the published `synthesis.sites` of a catalytic family (row E2), so a reader can tell "priced at zero" from "skipped".

A catalytic QFT family keeps its phases as exact additions into the shared gradient, so it has no synthesised rotation: an
explicit `rotation_backend: ross_selinger` on it is published as a site with 0 rotations (`fallback_overlay.sites_of`,
`_quiet_reference`), which reads the same as a site the pricer never looked at. The note says which it is, in the entry
itself, for exactly the entries that hold 0 rotations because the family is catalytic and for no other.

This module edits nothing it composes (`fallback_overlay.synthesis_of` is frozen); it post-processes the block it returns.

SWITCH. `fullRun.synthesis.sites` is a strict object on the site (`synthesisPriceSchema`: method, rotations, tPerRotation),
so a `note` key is refused there until the site accepts an optional `note`. `ENABLED` is therefore False: with it off
`annotate` returns its argument unchanged (the same object), and every published byte is what it was. Turning it on is a
one-line change here, after the site release.
"""
from __future__ import annotations

import copy
from typing import Any, Dict, Optional

ENABLED = False
#: The constructions that hold synthesised rotations; any other construction of a designed family has none.
SYNTHESISED = ("native", "banded")
NOTE_KEY = "note"
CATALYTIC_NOTE = ("catalytic family: its phases are exact additions into the shared gradient, so it holds no rotation to "
                  "synthesise; priced at zero rotations, not skipped")


def annotate(synthesis: Dict[str, Any], base: Optional[Dict[str, Any]], *, enabled: Optional[bool] = None) -> Dict[str, Any]:
    """`synthesis` (`fallback_overlay.synthesis_of`) with a note on each site that holds 0 rotations because its family is
    catalytic in `base` (the projection the synthesis was priced on: its `families` entries state each construction).
    Returns `synthesis` itself when the switch is off or nothing needs a note."""
    on = ENABLED if enabled is None else enabled
    if not on or not base:
        return synthesis
    families = base.get("families") or {}
    notes = {site: CATALYTIC_NOTE for site, entry in synthesis.get("sites", {}).items()
             if int(entry["rotations"]) == 0 and site in families
             and families[site].get("construction", "native") not in SYNTHESISED}
    if not notes:
        return synthesis
    out = copy.deepcopy(synthesis)
    for site, text in notes.items():
        out["sites"][site][NOTE_KEY] = text
    return out
