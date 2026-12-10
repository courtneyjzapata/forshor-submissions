# From the synthback synthesis package.
"""Independent rigorous certifier for single-qubit Clifford+T words.

Target: the phase gate P(tau) = diag(1, e^{2 pi i tau}), tau an exact Fraction
(turns).  U is an exact 2x2 matrix over D[omega] (see `words.word_to_matrix`);
it is checked to be exactly unitary before any metric is evaluated.

Metrics (all returned as rigorous mpmath.iv enclosures; endpoints are rounded
outward only, never down on the upper side):

* "op_phase_sensitive":  ||U - P(tau)||_2  (spectral norm, no phase freedom;
  Ross-Selinger "on the nose").  Evaluated from D = U - P via
  sigma_max^2 = (F + sqrt(F^2 - 4|det D|^2)) / 2 with F = ||D||_F^2,
  intersected with the always-valid bracket [sqrt(F/2), sqrt(F)].
* "op_projective":  min over global phase theta of ||e^{i theta} U - P(tau)||_2.
  For 2x2 unitaries, with W = P^dag U having eigenphases alpha, beta and
  Delta in [0, pi] their shorter arc, the optimum centres both eigenvalues
  on 1 and equals 2 sin(Delta/4).  Since |Tr W| = 2 cos(Delta/2), this is
  sqrt(2 - |Tr(U^dag P)|) exactly.
* "diamond_unnormalized":  ||U.U^dag - P.P^dag||_diamond with the unnormalized
  diamond norm max ||(Phi (x) I) rho||_1 (KLMPP arXiv:2203.10064 Eq. (5)).
  For unitary channels this is 2 sqrt(1 - nu^2), nu the distance from 0 to
  the numerical range of W; for a qubit nu = |Tr W|/2, giving
  2 sqrt(1 - |Tr(U^dag P)/2|^2) = sqrt(4 - |Tr(U^dag P)|^2).
  This is KLMPP Lemma 3.6 (also the error() of the common gridsynth tool).

Every quantity that is mathematically nonnegative (or bounded by a known
constant, e.g. |Tr| <= 2 for unitaries) has its enclosure intersected with
that range; such an intersection is sound and only tightens the interval.
An empty intersection raises, since it can only mean a bug.

Note: mpmath.iv's precision is a process-wide setting; it is set and
restored under a lock here.
"""

from __future__ import annotations

import threading
from fractions import Fraction
from typing import Literal

from mpmath import iv
from mpmath.libmp import fzero, finf, fninf, fnan, mpf_lt, mpf_sign

from .words import IDENTITY, Mat, adjoint, matmul

Metric = Literal["op_phase_sensitive", "op_projective", "diamond_unnormalized"]
METRICS = ("op_phase_sensitive", "op_projective", "diamond_unnormalized")
MIN_PREC_BITS = 64

# Re-entrant: synth.common / synth.mixed hold this same lock (IV_LOCK) while calling distance().
_LOCK = threading.RLock()
IV_LOCK = _LOCK  # the single lock guarding mpmath.iv's process-wide precision


# ---------------------------------------------------------------- interval helpers
def _mpf_to_fraction(t) -> Fraction | None:
    """Exact value of a raw mpf tuple, or None for inf/nan."""
    if t in (finf, fninf, fnan):
        return None
    if t == fzero:
        return Fraction(0)
    sign, man, exp, _ = t
    v = Fraction(man) * (Fraction(2) ** exp)
    return -v if sign else v


def interval_endpoints(x) -> tuple[Fraction, Fraction]:
    """Exact (lower, upper) endpoints of an iv interval as Fractions.

    Raises ValueError for unbounded / nan endpoints.
    """
    a, b = x._mpi_
    fa, fb = _mpf_to_fraction(a), _mpf_to_fraction(b)
    if fa is None or fb is None:
        raise ValueError(f"interval has non-finite endpoint: {x}")
    return fa, fb


def _intersect(x, lo, hi):
    """x intersected with [lo, hi] (lo/hi given as ints); raise if empty."""
    a, b = x._mpi_
    la, lb = iv.mpf(lo)._mpi_[0], iv.mpf(hi)._mpi_[1]
    if mpf_lt(a, la):
        a = la
    if mpf_lt(lb, b):
        b = lb
    if mpf_lt(b, a):
        raise ArithmeticError(f"empty enclosure {x} vs [{lo}, {hi}]: certifier bug")
    return iv.make_mpf((a, b))


def _intersect_iv(x, y):
    a1, b1 = x._mpi_
    a2, b2 = y._mpi_
    a = a2 if mpf_lt(a1, a2) else a1
    b = b2 if mpf_lt(b2, b1) else b1
    if mpf_lt(b, a):
        raise ArithmeticError(f"empty enclosure {x} & {y}: certifier bug")
    return iv.make_mpf((a, b))


def _nonneg(x):
    a, b = x._mpi_
    if mpf_sign(b) < 0:
        raise ArithmeticError(f"enclosure {x} of a nonnegative quantity is negative: certifier bug")
    if mpf_sign(a) < 0:
        a = fzero
    return iv.make_mpf((a, b))


def _sq(x):
    return x ** 2  # mpi_pow_int: nonnegative even for sign-mixed intervals


def _abs2(re, im):
    return _sq(re) + _sq(im)


# ---------------------------------------------------------------- checks
def _check_turn(turn) -> Fraction:
    if isinstance(turn, bool) or not isinstance(turn, (Fraction, int)):
        raise TypeError(f"turn must be an exact Fraction or int, got {type(turn).__name__}")
    t = Fraction(turn) % 1  # exact reduction to [0, 1)
    if t > Fraction(1, 2):
        t -= 1  # (-1/2, 1/2]: keeps 2*pi*t small for interval trig
    return t


def _check_unitary(U: Mat) -> None:
    try:
        ok = matmul(adjoint(U), U) == IDENTITY
    except (AttributeError, TypeError, IndexError) as e:
        raise TypeError("U must be a 2x2 tuple of DOmega entries") from e
    if not ok:
        raise ValueError("U is not exactly unitary")


def required_prec_bits(eps: Fraction) -> int:
    """4*ceil(log2(1/eps)) + 64 (log2 bounded above exactly via bit lengths)."""
    eps = Fraction(eps)
    if eps <= 0:
        raise ValueError("eps must be positive")
    inv = 1 / eps
    lg = max(0, inv.numerator.bit_length() - inv.denominator.bit_length() + 1)  # >= ceil(log2(1/eps))
    return 4 * lg + MIN_PREC_BITS


# ---------------------------------------------------------------- main API
def _distance_at_current_prec(U: Mat, t: Fraction, metric: str):
    theta = 2 * iv.pi * iv.mpf(t.numerator) / iv.mpf(t.denominator)
    c = _intersect(iv.cos(theta), -1, 1)
    s = _intersect(iv.sin(theta), -1, 1)
    (u00r, u00i), (u01r, u01i) = U[0][0].to_iv(), U[0][1].to_iv()
    (u10r, u10i), (u11r, u11i) = U[1][0].to_iv(), U[1][1].to_iv()

    if metric == "op_phase_sensitive":
        # D = U - diag(1, c + i s)
        d00 = (u00r - 1, u00i)
        d01 = (u01r, u01i)
        d10 = (u10r, u10i)
        d11 = (u11r - c, u11i - s)
        F = _abs2(*d00) + _abs2(*d01) + _abs2(*d10) + _abs2(*d11)
        det_r = (d00[0] * d11[0] - d00[1] * d11[1]) - (d01[0] * d10[0] - d01[1] * d10[1])
        det_i = (d00[0] * d11[1] + d00[1] * d11[0]) - (d01[0] * d10[1] + d01[1] * d10[0])
        disc = _nonneg(_sq(F) - 4 * _abs2(det_r, det_i))
        smax2 = _nonneg((F + iv.sqrt(disc)) / 2)
        smax2 = _intersect_iv(smax2, iv.make_mpf((_nonneg(F / 2)._mpi_[0], F._mpi_[1])))
        return iv.sqrt(smax2)

    # Tr(U^dag P) has modulus |u00 + u11 e^{-i theta}|
    tr_r = u00r + u11r * c + u11i * s
    tr_i = u00i + u11i * c - u11r * s
    tt = _intersect(_abs2(tr_r, tr_i), 0, 4)  # |Tr|^2 <= 4 for unitaries
    if metric == "diamond_unnormalized":
        return iv.sqrt(_nonneg(4 - tt))
    if metric == "op_projective":
        return iv.sqrt(_nonneg(2 - _intersect(iv.sqrt(tt), 0, 2)))
    raise AssertionError(metric)


def distance(U: Mat, turn: Fraction, metric: Metric, prec_bits: int):
    """Rigorous interval enclosure of the `metric` distance from U to P(turn).

    See the module docstring for the exact definition of each metric.
    `prec_bits` (>= 64) is the mpmath.iv working precision.  Returns an
    mpmath.iv interval (mpmath.mpi) that is guaranteed to contain the true value.
    """
    if metric not in METRICS:
        raise ValueError(f"metric must be one of {METRICS}, got {metric!r}")
    if not isinstance(prec_bits, int) or prec_bits < MIN_PREC_BITS:
        raise ValueError(f"prec_bits must be an int >= {MIN_PREC_BITS}")
    t = _check_turn(turn)
    _check_unitary(U)
    with _LOCK:
        old = iv.prec
        try:
            iv.prec = prec_bits
            return _distance_at_current_prec(U, t, metric)
        finally:
            iv.prec = old


def certify(U: Mat, turn: Fraction, eps: Fraction, metric: Metric, prec_bits: int | None = None) -> bool:
    """True iff the rigorous enclosure's upper end is <= eps (exact comparison).

    Precision is max(prec_bits, 4*log2(1/eps) + 64).  eps must be an exact
    positive Fraction or int.
    """
    if isinstance(eps, bool) or not isinstance(eps, (Fraction, int)):
        raise TypeError("eps must be an exact Fraction or int")
    eps = Fraction(eps)
    prec = max(required_prec_bits(eps), prec_bits or 0)
    enc = distance(U, turn, metric, prec)
    a, b = enc._mpi_
    ub = _mpf_to_fraction(b)
    if ub is None:
        return False
    return ub <= eps
