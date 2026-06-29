"""
diffusion.py — DEEP CIPHERTEXT-FEEDBACK diffusion (THE NOVELTY).

The feedback state S(k) depends on ALL previously produced ciphertext bytes
C(0..k-1). Therefore the per-pixel encoding rule and DNA key bases at position k
are a function of the accumulated ciphertext and cannot be fixed or predicted by
any chosen plaintext (breaks the "equivalent key" assumption behind CPA).

Integer-path contract: the chaotic streams are computed once in float64, cast to
integers at the documented boundary, and NO float re-enters the byte path.
"""
import math
import hashlib
import numpy as np
from chaos_maps import logistic_stream, tent_stream
from dna import ENC, DEC

# Python-int tables for the tight sequential loop (avoid numpy-scalar overhead).
_ENC = [[int(ENC[r, c]) for c in range(4)] for r in range(9)]
_DEC = [[int(DEC[r, b]) for b in range(4)] for r in range(9)]

_GOLD = 0x9E3779B1
_MASK32 = 0xFFFFFFFF


def _ivb(material, b):
    """Key-derived per-block IV byte (reproducible at decryption)."""
    return hashlib.sha256(material + int(b).to_bytes(4, "big")).digest()[0]


def g_dna(x_L, s_k):
    """Deterministic integer mix -> 4 key bases in {0,1,2,3} (no float out)."""
    h = int(math.floor(x_L * 4294967296.0)) & _MASK32
    h = (h ^ ((s_k * _GOLD) & _MASK32)) & _MASK32
    return (h & 3, (h >> 2) & 3, (h >> 4) & 3, (h >> 6) & 3)


def _streams(seeds, n):
    """Precompute the per-position integer streams used by the loop."""
    rho = logistic_stream(seeds["x0_L"], seeds["mu"], n)
    t = tent_stream(seeds["x0_T"], seeds["tent_r"], n)
    rho_byte = (np.floor(rho * 256.0).astype(np.int64) & 0xFF).tolist()
    xL_int = (np.floor(rho * 4294967296.0).astype(np.int64) & _MASK32).tolist()
    t_int = np.floor(t * 1e8).astype(np.int64).tolist()
    return rho_byte, xL_int, t_int


def diffuse(p_perm, seeds, iv, block_size=0):
    """Forward diffusion. p_perm: uint8[T] -> C: uint8[T].

    block_size=0 (default) is the strict whole-image feedback (maximal CPA
    resistance, bit-identical to the original cipher). 0<block_size<T confines
    the feedback to independent blocks, each reset to a key-derived IV, which
    bounds error propagation for robustness (a tunable design knob).
    """
    n = p_perm.size
    rho_byte, xL_int, t_int = _streams(seeds, n)
    p = p_perm.tolist()
    C = []
    append = C.append
    ENC_, DEC_, GOLD, M32 = _ENC, _DEC, _GOLD, _MASK32
    S = iv
    Cprev = iv
    if 0 < block_size < n:
        mat = seeds["material"]
        for k, (pk, rb, xl, ti) in enumerate(zip(p, rho_byte, xL_int, t_int)):
            if k % block_size == 0:
                S = _ivb(mat, k // block_size); Cprev = 0
            S = (S ^ Cprev ^ rb) & 0xFF
            rule = ((ti + S) % 8) + 1
            h = (xl ^ ((S * GOLD) & M32)) & M32
            kd0 = h & 3; kd1 = (h >> 2) & 3; kd2 = (h >> 4) & 3; kd3 = (h >> 6) & 3
            er = ENC_[rule]; dr = DEC_[rule]
            e0 = (er[(pk >> 6) & 3] + kd0) & 3
            e1 = (er[(pk >> 4) & 3] + kd1) & 3
            e2 = (er[(pk >> 2) & 3] + kd2) & 3
            e3 = (er[pk & 3] + kd3) & 3
            append((dr[e0] << 6) | (dr[e1] << 4) | (dr[e2] << 2) | dr[e3])
            Cprev = C[-1]
        return np.array(C, dtype=np.uint8)
    for pk, rb, xl, ti in zip(p, rho_byte, xL_int, t_int):
        S = (S ^ Cprev ^ rb) & 0xFF
        rule = ((ti + S) % 8) + 1
        h = (xl ^ ((S * GOLD) & M32)) & M32
        kd0 = h & 3; kd1 = (h >> 2) & 3; kd2 = (h >> 4) & 3; kd3 = (h >> 6) & 3
        er = ENC_[rule]
        dr = DEC_[rule]
        e0 = (er[(pk >> 6) & 3] + kd0) & 3
        e1 = (er[(pk >> 4) & 3] + kd1) & 3
        e2 = (er[(pk >> 2) & 3] + kd2) & 3
        e3 = (er[pk & 3] + kd3) & 3
        append((dr[e0] << 6) | (dr[e1] << 4) | (dr[e2] << 2) | dr[e3])
        Cprev = C[-1]
    return np.array(C, dtype=np.uint8)


def undiffuse(c_arr, seeds, iv, block_size=0):
    """Inverse diffusion. c_arr: uint8[T] -> p_perm: uint8[T]. Mirror of diffuse;
    block_size must match the value used during encryption."""
    n = c_arr.size
    rho_byte, xL_int, t_int = _streams(seeds, n)
    c = c_arr.tolist()
    P = []
    append = P.append
    ENC_, DEC_, GOLD, M32 = _ENC, _DEC, _GOLD, _MASK32
    S = iv
    Cprev = iv
    if 0 < block_size < n:
        mat = seeds["material"]
        for k, (ck, rb, xl, ti) in enumerate(zip(c, rho_byte, xL_int, t_int)):
            if k % block_size == 0:
                S = _ivb(mat, k // block_size); Cprev = 0
            S = (S ^ Cprev ^ rb) & 0xFF
            rule = ((ti + S) % 8) + 1
            h = (xl ^ ((S * GOLD) & M32)) & M32
            kd0 = h & 3; kd1 = (h >> 2) & 3; kd2 = (h >> 4) & 3; kd3 = (h >> 6) & 3
            er = ENC_[rule]; dr = DEC_[rule]
            b0 = (er[(ck >> 6) & 3] - kd0) & 3
            b1 = (er[(ck >> 4) & 3] - kd1) & 3
            b2 = (er[(ck >> 2) & 3] - kd2) & 3
            b3 = (er[ck & 3] - kd3) & 3
            append((dr[b0] << 6) | (dr[b1] << 4) | (dr[b2] << 2) | dr[b3])
            Cprev = ck
        return np.array(P, dtype=np.uint8)
    for ck, rb, xl, ti in zip(c, rho_byte, xL_int, t_int):
        S = (S ^ Cprev ^ rb) & 0xFF
        rule = ((ti + S) % 8) + 1
        h = (xl ^ ((S * GOLD) & M32)) & M32
        kd0 = h & 3; kd1 = (h >> 2) & 3; kd2 = (h >> 4) & 3; kd3 = (h >> 6) & 3
        er = ENC_[rule]
        dr = DEC_[rule]
        b0 = (er[(ck >> 6) & 3] - kd0) & 3
        b1 = (er[(ck >> 4) & 3] - kd1) & 3
        b2 = (er[(ck >> 2) & 3] - kd2) & 3
        b3 = (er[ck & 3] - kd3) & 3
        append((dr[b0] << 6) | (dr[b1] << 4) | (dr[b2] << 2) | dr[b3])
        Cprev = ck
    return np.array(P, dtype=np.uint8)
