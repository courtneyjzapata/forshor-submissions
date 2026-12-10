# From the synthback synthesis package.
"""The Ross-Selinger word for a phase gate P(turn) at a tolerance, as recorded in `words-v1.json`.

The preparation driver asks for the word of P(turn), turn = (2^k - 1) / 2^k, at the per-word tolerance
tol = budget / (b - 3) of each uniform catalyst width b and preparation budget at the four deltas. The table holds the word
the certified synthesiser (Ross-Selinger through pygridsynth 2.0.0) returned for every such (turn, tol), b = 4..64. The
driver verifies each returned word from the exact ring (`exact.certify`) before it counts, so a recorded word is never
trusted on its own; a (turn, tol) that is not in the table is refused by name.
"""
from __future__ import annotations

import json
from fractions import Fraction
from pathlib import Path

from ..exact.words import t_count

TABLE = Path(__file__).resolve().parents[3] / "words-v1.json"
_INDEX = None


def _index() -> dict:
    global _INDEX
    if _INDEX is None:
        doc = json.loads(TABLE.read_text())
        index = {}
        for delta, budget in doc["budgets"].items():
            budget = Fraction(budget)
            for b, words in doc["words"][delta].items():
                tol = budget / (int(b) - 3)
                for k, word in zip(range(4, int(b) + 1), words):
                    if index.setdefault((Fraction((1 << k) - 1, 1 << k), tol), word) != word:
                        raise ValueError(f"two recorded words for turn {k} bits at tolerance {tol}")
        _INDEX = index
    return _INDEX


def rs_word(turn: Fraction, eps: Fraction) -> tuple[str, int]:
    """(chronological Clifford+T word for P(turn) up to global phase, its T count), as recorded for (turn, eps)."""
    if isinstance(turn, bool) or not isinstance(turn, (int, Fraction)):
        raise TypeError("turn must be an exact Fraction")
    if isinstance(eps, bool) or not isinstance(eps, (int, Fraction)) or not 0 < eps < 2:
        raise ValueError("eps must be an exact Fraction in (0, 2)")
    word = _index().get((Fraction(turn) % 1, Fraction(eps)))
    if word is None:
        raise ValueError(f"no recorded word for turn {turn} at tolerance {eps}")
    return word, t_count(word)


__all__ = ["rs_word"]
