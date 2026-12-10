"""The grid ForShor's `Shor.PhaseLeaf.*` and `Shor.ppExtra` / `Shor.siteExcess` are checked against
(`data/signed_product_lean_grid.json`, copied into `Implementation/QubitCount/LeafPeakGrid.lean` and
`Framework/PhaseLeafQubits.lean`) is the pricer's own output: each test recomputes a block of the table with the Python
function the Lean statement is paired with, so a change to the pricer's arithmetic fails here and the table (and the Lean
guards) must be regenerated together.

Pairs (Lean statement : Python function):
  Shor.PhaseLeaf.shellQubitsTotal / boardLeafQubits / shellQubitCharge : signed_product_leaf.shell_qubits_total /
      board_leaf_qubits / shell_qubit_charge
  Shor.PhaseLeaf.shellLeafT / boardLeafT : signed_product_leaf.shell_leaf_t_square / board_leaf_t_square
  Shor.ppExtra : signed_product_overlay.pp_extra_qubits (the PhaseProduct board rule)
  Shor.siteExcess with Shor.PhaseLeaf.phaseCharge : qft_overlay.site_excess with the leaves of
      signed_product_leaf.phase_charge, less the same without (the full order-finding board rule)
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))

from export_v2 import qft_overlay, signed_product_leaf as S, signed_product_overlay as O  # noqa: E402

GRID = json.loads((Path(__file__).parent / "data" / "signed_product_lean_grid.json").read_bytes())


def test_charge_grid_is_the_pricers():
    # Fails if the shell or board qubit formulas, or the charge's floor at zero, change.
    assert len(GRID["charge"]) == 209
    for lx, lz, total, board, charge in GRID["charge"]:
        assert (S.shell_qubits_total(lx, lz), S.board_leaf_qubits(lx, lz), S.shell_qubit_charge(lx, lz)) == (total, board, charge)
        assert charge == max(0, total - board)
    assert all(c == 2 * w + 1 for w, w2, _t, _b, c in GRID["charge"] if w == w2)


def test_t_grid_is_the_pricers():
    # Fails if a leaf's T formula changes (the saving is 24 w - 16 per w x w leaf).
    for w, shell, board in GRID["t"]:
        assert (S.shell_leaf_t_square(w), S.board_leaf_t_square(w)) == (shell, board) and board - shell == 24 * w - 16


def test_pp_extra_grid_is_the_pricers():
    # Fails if the PhaseProduct board's path rule (table peak, parent extra, leaf hold, charge) changes.
    seen = set()
    for row in GRID["pp_paths"]:
        paths = [dict(zip(("tablePeak", "parentExtra", "leafProducts", "leafHold"), p)) for p in row["paths"]]
        assert O.pp_extra_qubits(paths) == row["extra"]
        seen.add(row["extra"] > 0)
    assert seen == {True, False}                      # the grid has absorbed and peak-raising rows


def test_site_excess_grid_is_the_pricers():
    # Fails if the full board's phase rule (extra + largest leaf charge, less the run's peak, floored) changes.
    seen = set()
    for row in GRID["sites"]:
        sites = {f"p{i}": e for i, (e, _c) in enumerate(row["sites"])}
        leaf = {f"p{i}": c for i, (_e, c) in enumerate(row["sites"]) if c}
        assert max(sites.values()) == row["peak"]
        got = qft_overlay.site_excess(sites, row["peak"], {}, leaf=leaf) - qft_overlay.site_excess(sites, row["peak"], {}, leaf={})
        assert int(got) == row["excess"]
        seen.add(row["excess"] > 0)
    assert seen == {True, False}


def test_phase_charge_is_the_largest_leaf_charge():
    # Fails if a phase's charge becomes a sum, or counts a leaf that does not run.
    shapes = [(3, 3), (10, 10), (29, 29), (8, 64)]
    assert S.phase_charge(shapes) == max(S.shell_qubit_charge(a, b) for a, b in shapes) == 59
    assert S.phase_charge([]) == 0
