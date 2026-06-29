"""
chaos_maps.py — chaotic maps (float64 ONLY).

Per the integer-path contract, floats live here and nowhere downstream of the
documented extraction casts. Every stream discards a FIXED TRANSIENT before
collecting output; the constant is identical at encrypt and decrypt.
"""
import math
import numpy as np

TRANSIENT = 1000


def improved_logistic_step(x, mu):
    """x(n+1) = ( mu*x*(1-x) + (4-mu)/4 * sin(pi*x) ) mod 1.0"""
    return (mu * x * (1.0 - x) + (4.0 - mu) / 4.0 * math.sin(math.pi * x)) % 1.0


def tent_step(x, r):
    """Tent map, r in (0,2]."""
    return r * x if x < 0.5 else r * (1.0 - x)


def henon_step(x, y, a=1.4, b=0.3):
    return 1.0 - a * x * x + y, b * x


def logistic_stream(x0, mu, n, transient=TRANSIENT):
    """n post-transient values of the improved logistic map.

    The map step is inlined (bit-identical to improved_logistic_step) to avoid
    ~10^6 function calls per encryption.
    """
    sin, pi = math.sin, math.pi
    c = (4.0 - mu) / 4.0
    x = x0
    for _ in range(transient):
        x = (mu * x * (1.0 - x) + c * sin(pi * x)) % 1.0
    out = np.empty(n, dtype=np.float64)
    for k in range(n):
        x = (mu * x * (1.0 - x) + c * sin(pi * x)) % 1.0
        out[k] = x
    return out


def tent_stream(x0, r, n, transient=TRANSIENT):
    """n post-transient values of the tent map (step inlined)."""
    guard = 0.5 / r if r != 0 else 0.123456789
    x = x0
    for _ in range(transient):
        x = r * x if x < 0.5 else r * (1.0 - x)
        if x == 0.0:
            x = guard
    out = np.empty(n, dtype=np.float64)
    for k in range(n):
        x = r * x if x < 0.5 else r * (1.0 - x)
        if x == 0.0:
            x = guard
        out[k] = x
    return out


def henon_argsort_perm(x0, y0, n, transient=TRANSIENT):
    """Permutation index of length n from the Henon x-sequence (argsort).

    Seeds (0,1) are mapped into the Henon attractor basin so the orbit stays
    bounded (no divergence to inf), keeping the permutation high-quality.
    """
    a, b = 1.4, 0.3
    x = x0 * 0.6 - 0.3   # -> [-0.3, 0.3]
    y = y0 * 0.4 - 0.2   # -> [-0.2, 0.2]
    for _ in range(transient):
        x, y = 1.0 - a * x * x + y, b * x
    seq = np.empty(n, dtype=np.float64)
    for k in range(n):
        x, y = 1.0 - a * x * x + y, b * x
        seq[k] = x
    return np.argsort(seq, kind="stable").astype(np.int64)
