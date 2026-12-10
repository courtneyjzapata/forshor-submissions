# From the synthback synthesis package.
"""Exact rings Z[omega] and D[omega] = Z[omega][1/sqrt2], omega = e^{i pi/4}.

All arithmetic is on Python ints; nothing here is approximate except the
explicitly named conversions `to_mpc` (non-rigorous, for reports) and
`to_iv` (rigorous mpmath.iv enclosure of the real and imaginary parts).
"""

from __future__ import annotations

from mpmath import iv, mp, mpc, mpf, sqrt as _mp_sqrt


class ZOmega:
    """a*omega^3 + b*omega^2 + c*omega + d with integer a, b, c, d (omega^4 = -1)."""

    __slots__ = ("a", "b", "c", "d")

    def __init__(self, a: int, b: int, c: int, d: int):
        for v in (a, b, c, d):
            if not isinstance(v, int) or isinstance(v, bool):
                raise TypeError(f"ZOmega coefficients must be int, got {v!r}")
        self.a, self.b, self.c, self.d = a, b, c, d

    # coefficient list in increasing powers of omega: [d, c, b, a]
    def _coeffs(self):
        return (self.d, self.c, self.b, self.a)

    @staticmethod
    def _from_coeffs(p):
        return ZOmega(p[3], p[2], p[1], p[0])

    def __add__(self, o):
        o = _as_z(o)
        return ZOmega(self.a + o.a, self.b + o.b, self.c + o.c, self.d + o.d)

    __radd__ = __add__

    def __neg__(self):
        return ZOmega(-self.a, -self.b, -self.c, -self.d)

    def __sub__(self, o):
        return self + (-_as_z(o))

    def __rsub__(self, o):
        return _as_z(o) - self

    def __mul__(self, o):
        o = _as_z(o)
        x, y = self._coeffs(), o._coeffs()
        r = [0, 0, 0, 0]
        for i in range(4):
            if x[i] == 0:
                continue
            for j in range(4):
                k = i + j
                if k >= 4:  # omega^4 = -1
                    r[k - 4] -= x[i] * y[j]
                else:
                    r[k] += x[i] * y[j]
        return ZOmega._from_coeffs(r)

    __rmul__ = __mul__

    def conj(self) -> "ZOmega":
        """Complex conjugate: omega -> omega^-1 = -omega^3, omega^2 -> -omega^2, omega^3 -> -omega."""
        return ZOmega(-self.c, -self.b, -self.a, self.d)

    def is_zero(self) -> bool:
        return self.a == 0 and self.b == 0 and self.c == 0 and self.d == 0

    def div_sqrt2(self) -> "ZOmega | None":
        """Exact z / sqrt2 if it lies in Z[omega], else None.

        z / sqrt2 = z * sqrt2 / 2 and sqrt2 = omega - omega^3.
        """
        t = self * SQRT2
        if any(v % 2 for v in (t.a, t.b, t.c, t.d)):
            return None
        return ZOmega(t.a // 2, t.b // 2, t.c // 2, t.d // 2)

    def __eq__(self, o):
        if isinstance(o, int) and not isinstance(o, bool):
            o = ZOmega(0, 0, 0, o)
        if not isinstance(o, ZOmega):
            return NotImplemented
        return (self.a, self.b, self.c, self.d) == (o.a, o.b, o.c, o.d)

    def __hash__(self):
        return hash(("ZOmega", self.a, self.b, self.c, self.d))

    def __repr__(self):
        return f"ZOmega({self.a}, {self.b}, {self.c}, {self.d})"

    # value = (d + (c - a)/sqrt2) + i (b + (c + a)/sqrt2)
    def to_mpc(self, prec: int) -> mpc:
        """Non-rigorous numerical value at `prec` bits (reports / cross-checks only)."""
        with mp.workprec(prec):
            r2 = _mp_sqrt(2)
            return mpc(mpf(self.d) + mpf(self.c - self.a) / r2, mpf(self.b) + mpf(self.c + self.a) / r2)

    def to_iv(self, k: int = 0):
        """Rigorous enclosure (re, im) of z / sqrt2^k at the current iv.prec.

        Exact integer parts are combined with an outward-rounded 1/sqrt2^(k+1)
        factor; for even exponents the power of two is exact.
        """
        # z / sqrt2^k = [ (d*sqrt2 + (c - a)) + i (b*sqrt2 + (c + a)) ] / sqrt2^(k+1)
        n = k + 1
        if n % 2 == 0:
            s_re = iv.mpf(self.d) * _iv_sqrt2() + iv.mpf(self.c - self.a)
            s_im = iv.mpf(self.b) * _iv_sqrt2() + iv.mpf(self.c + self.a)
            scale = iv.ldexp(iv.mpf(1), -(n // 2))
        else:
            # multiply numerator by sqrt2 once more: (d*2 + (c-a)*sqrt2) / 2^((n+1)/2)
            s_re = iv.mpf(2 * self.d) + iv.mpf(self.c - self.a) * _iv_sqrt2()
            s_im = iv.mpf(2 * self.b) + iv.mpf(self.c + self.a) * _iv_sqrt2()
            scale = iv.ldexp(iv.mpf(1), -((n + 1) // 2))
        return s_re * scale, s_im * scale


def _iv_sqrt2():
    return iv.sqrt(iv.mpf(2))


def _as_z(o) -> ZOmega:
    if isinstance(o, ZOmega):
        return o
    if isinstance(o, int) and not isinstance(o, bool):
        return ZOmega(0, 0, 0, o)
    raise TypeError(f"cannot coerce {o!r} to ZOmega")


SQRT2 = ZOmega(-1, 0, 1, 0)  # omega - omega^3


class DOmega:
    """z / sqrt2^k with z in Z[omega] and integer k (k may be negative).

    Equality and hashing are on the reduced (canonical) form, so two
    representations of the same number compare equal.
    """

    __slots__ = ("z", "k")

    def __init__(self, z: ZOmega, k: int):
        if not isinstance(z, ZOmega):
            z = _as_z(z)
        if not isinstance(k, int) or isinstance(k, bool):
            raise TypeError("k must be int")
        self.z, self.k = z, k

    def reduce(self) -> "DOmega":
        """Canonical form: smallest k (zero maps to (0, 0))."""
        if self.z.is_zero():
            return DOmega(ZOmega(0, 0, 0, 0), 0)
        z, k = self.z, self.k
        while True:
            q = z.div_sqrt2()
            if q is None:
                return DOmega(z, k)
            z, k = q, k - 1

    def _lift(self, k: int) -> ZOmega:
        """Numerator at denominator exponent k >= self.k."""
        z = self.z
        e = k - self.k
        if e < 0:
            raise ValueError("cannot lower denominator exponent")
        if e % 2:
            z = z * SQRT2
        return z * (2 ** (e // 2))

    def __add__(self, o):
        o = _as_d(o)
        k = max(self.k, o.k)
        return DOmega(self._lift(k) + o._lift(k), k).reduce()

    __radd__ = __add__

    def __neg__(self):
        return DOmega(-self.z, self.k)

    def __sub__(self, o):
        return self + (-_as_d(o))

    def __rsub__(self, o):
        return _as_d(o) - self

    def __mul__(self, o):
        o = _as_d(o)
        return DOmega(self.z * o.z, self.k + o.k).reduce()

    __rmul__ = __mul__

    def conj(self) -> "DOmega":
        return DOmega(self.z.conj(), self.k)  # sqrt2 is real

    def __eq__(self, o):
        try:
            o = _as_d(o)
        except TypeError:
            return NotImplemented
        a, b = self.reduce(), o.reduce()
        return a.k == b.k and a.z == b.z

    def __hash__(self):
        r = self.reduce()
        return hash(("DOmega", r.z, r.k))

    def __repr__(self):
        return f"DOmega({self.z!r}, {self.k})"

    def to_mpc(self, prec: int) -> mpc:
        """Non-rigorous numerical value at `prec` bits (reports / cross-checks only)."""
        with mp.workprec(prec + 16):
            v = self.z.to_mpc(prec + 16) / _mp_sqrt(2) ** self.k
        with mp.workprec(prec):
            return +v

    def to_iv(self):
        """Rigorous (re, im) interval enclosure at the current iv.prec."""
        return self.z.to_iv(self.k)


def _as_d(o) -> DOmega:
    if isinstance(o, DOmega):
        return o
    return DOmega(_as_z(o), 0)
