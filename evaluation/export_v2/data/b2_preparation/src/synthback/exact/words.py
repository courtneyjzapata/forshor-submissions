# From the synthback synthesis package.
"""Exact reconstruction of single-qubit Clifford+T words over D[omega].

Alphabet: H, T, S, X, W with
    H = (1/sqrt2) [[1, 1], [1, -1]],  T = diag(1, omega),  S = diag(1, i),
    X = [[0, 1], [1, 0]],             W = omega * I   (global phase, kept exactly).

Word order must always be stated explicitly (SYNTHESIS_METHODS_REVIEW.md:
gridsynth-style / trasyn strings are matrix products and need reversal to be read
as a chronological circuit):
    "chronological":  word[0] is applied first, U = G[n-1] ... G[1] G[0];
    "matrix_product": the string is the matrix product, U = G[0] G[1] ... G[n-1].
"""

from __future__ import annotations

from typing import Literal

from .ring import DOmega, ZOmega

Mat = tuple[tuple[DOmega, DOmega], tuple[DOmega, DOmega]]


def _d(a, b, c, d, k=0) -> DOmega:
    return DOmega(ZOmega(a, b, c, d), k).reduce()


_0 = _d(0, 0, 0, 0)
_1 = _d(0, 0, 0, 1)
_W = _d(0, 0, 1, 0)  # omega
_I = _d(0, 1, 0, 0)  # i = omega^2
_H = _d(0, 0, 0, 1, 1)  # 1/sqrt2

IDENTITY: Mat = ((_1, _0), (_0, _1))

GATES: dict[str, Mat] = {
    "H": ((_H, _H), (_H, -_H)),
    "T": ((_1, _0), (_0, _W)),
    "S": ((_1, _0), (_0, _I)),
    "X": ((_0, _1), (_1, _0)),
    "W": ((_W, _0), (_0, _W)),
}


def matmul(A: Mat, B: Mat) -> Mat:
    return (
        (A[0][0] * B[0][0] + A[0][1] * B[1][0], A[0][0] * B[0][1] + A[0][1] * B[1][1]),
        (A[1][0] * B[0][0] + A[1][1] * B[1][0], A[1][0] * B[0][1] + A[1][1] * B[1][1]),
    )


def adjoint(A: Mat) -> Mat:
    return ((A[0][0].conj(), A[1][0].conj()), (A[0][1].conj(), A[1][1].conj()))


def _check_word(word: str) -> None:
    if not isinstance(word, str):
        raise TypeError("word must be str")
    bad = set(word) - set(GATES)
    if bad:
        raise ValueError(f"letters {sorted(bad)!r} not in alphabet {sorted(GATES)}")


def word_to_matrix(word: str, order: Literal["chronological", "matrix_product"]) -> Mat:
    """Exact 2x2 matrix of `word` (see module docstring for the two orders)."""
    _check_word(word)
    if order == "chronological":
        seq = reversed(word)
    elif order == "matrix_product":
        seq = iter(word)
    else:
        raise ValueError(f"order must be 'chronological' or 'matrix_product', got {order!r}")
    U = IDENTITY
    for g in seq:
        U = matmul(U, GATES[g])
    return U


def t_count(word: str) -> int:
    """Number of literal T letters in the word (no simplification is applied)."""
    _check_word(word)
    return word.count("T")
