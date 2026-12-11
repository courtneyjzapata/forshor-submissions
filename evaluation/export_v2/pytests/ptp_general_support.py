"""Synthetic PhaseTripleProduct tables on non-dyadic points, for the tests of the PhaseTripleProduct general-point path.

A table here builds the row of each point in turn in one register (a sum of shifted copies of the unit registers, one
`addScaled` per set bit), consumes it with `phaseProduct`, and undoes the additions. It is a valid table in STO's
contract without the point clause, and a long program: the tests use it for what the contract and the price read (the
points, the operation census and the widths), never as a good table.
"""
from __future__ import annotations

from typing import Any, Dict, List, Sequence, Tuple

TRIPLE = "PhaseTripleProduct"


def _point(p: str) -> Tuple[str, int]:
    if p == "inf":
        return ("frac", 0)
    if "/" in p:
        num, den = p.split("/")
        return ("frac", int(num) * int(den))
    return ("int", int(p))


def _row(k: int, p: str) -> List[int]:
    kind, v = _point(p)
    return [v ** j for j in range(k)] if kind == "int" else [v ** (k - 1 - j) for j in range(k)]


def _adds(dst: int, k: int, row: Sequence[int]) -> List[list]:
    """The additions that turn the unit register `dst` into `row` (whose `dst` entry is 1), and their undo."""
    assert row[dst] == 1, (dst, row)
    ops: List[list] = []
    for src, coeff in enumerate(row):
        if src == dst or coeff == 0:
            continue
        sign = 1 if coeff > 0 else -1
        for bit in range(abs(coeff).bit_length()):
            if (abs(coeff) >> bit) & 1:
                ops.append(["addScaled", dst, src, sign, bit])
    return ops


def row_table(k: int, points: Sequence[str], threshold: int) -> Dict[str, Any]:
    """A `PhaseTripleProduct` band: `3k - 2` points, each built in its own unit register, consumed, and undone."""
    assert len(points) == 3 * k - 2
    ops: List[list] = []
    for p in points:
        row = _row(k, p)
        # int z: the entry of register 0 is 1; frac m: the entry of register k-1 is 1 (point 0 and infinity are units)
        kind, v = _point(p)
        dst = 0 if kind == "int" else k - 1
        adds = _adds(dst, k, row)
        ops += adds + [["phaseProduct", dst]] + [["addScaled", o[1], o[2], -o[3], o[4]] for o in reversed(adds)]
    return {"threshold": threshold, "mode": TRIPLE, "k": k, "point_order": list(points), "operations": ops}


#: Two non-dyadic tables (3 and -3 are not signed powers of two) and one dyadic table, in a policy with the reference's
#: widest band (k = 6, dyadic), then k = 3 and k = 2 bands on non-dyadic points.
K3_POINTS = ["0", "inf", "1", "-1", "2", "3", "-3"]
K2_POINTS = ["0", "inf", "1", "3"]


def nondyadic_policy(ref: Dict[str, Any]) -> Dict[str, Any]:
    """`ref` is the reference PhaseTripleProduct policy (`policies/ref_ptp_2048.json`): its widest band (k = 6) is kept."""
    return {"name": "non-dyadic PhaseTripleProduct", "mode": TRIPLE,
            "bands": [ref["bands"][0], row_table(3, K3_POINTS, 300), row_table(2, K2_POINTS, 80)]}
