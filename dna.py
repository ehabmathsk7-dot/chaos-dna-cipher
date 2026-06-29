"""
dna.py — integer DNA layer (NO float). A=0, T=1, C=2, G=3.

8 encoding rules (paper s44147-023-00228-2, Table 1). Algebraic ops are a FIXED
rule-independent algebra over Z4: add/sub are exact inverses, xor self-inverse,
complement an involution. These guarantee bit-exact reversibility.
"""
import numpy as np

# symbol -> int
_SYM = {"A": 0, "T": 1, "C": 2, "G": 3}

# Table 1: ENC_SYMBOL[rule][two_bit_code 00,01,10,11]
_ENC_SYMBOL = {
    1: ["A", "G", "C", "T"],
    2: ["A", "C", "G", "T"],
    3: ["T", "G", "C", "A"],
    4: ["T", "C", "G", "A"],
    5: ["C", "T", "A", "G"],
    6: ["C", "A", "T", "G"],
    7: ["G", "T", "A", "C"],
    8: ["G", "A", "T", "C"],
}


def build_enc_dec():
    """ENC[rule][two_bits] -> base ;  DEC[rule][base] -> two_bits. Shape [9,4]."""
    ENC = np.zeros((9, 4), dtype=np.uint8)
    DEC = np.zeros((9, 4), dtype=np.uint8)
    for rule in range(1, 9):
        for code in range(4):
            base = _SYM[_ENC_SYMBOL[rule][code]]
            ENC[rule, code] = base
            DEC[rule, base] = code
    return ENC, DEC


ENC, DEC = build_enc_dec()


# ---- vectorized pixel <-> bases (MSB-pair first) ----
def encode_pixels(p, rule):
    """p:uint8[N], rule:uint8[N] (1..8) -> bases uint8[N,4]."""
    p = p.astype(np.uint8)
    codes = np.stack([(p >> 6) & 3, (p >> 4) & 3, (p >> 2) & 3, p & 3], axis=1)
    out = np.empty_like(codes, dtype=np.uint8)
    for j in range(4):
        out[:, j] = ENC[rule, codes[:, j]]
    return out


def decode_pixels(bases, rule):
    """bases:uint8[N,4], rule:uint8[N] -> p uint8[N]."""
    c0 = DEC[rule, bases[:, 0]]
    c1 = DEC[rule, bases[:, 1]]
    c2 = DEC[rule, bases[:, 2]]
    c3 = DEC[rule, bases[:, 3]]
    return ((c0 << 6) | (c1 << 4) | (c2 << 2) | c3).astype(np.uint8)


# ---- scalar pixel <-> bases (for the sequential diffusion loop) ----
def encode_pixel_scalar(p, rule):
    return (ENC[rule, (p >> 6) & 3], ENC[rule, (p >> 4) & 3],
            ENC[rule, (p >> 2) & 3], ENC[rule, p & 3])


def decode_pixel_scalar(b, rule):
    return ((DEC[rule, b[0]] << 6) | (DEC[rule, b[1]] << 4)
            | (DEC[rule, b[2]] << 2) | DEC[rule, b[3]]) & 0xFF


# ---- algebra over Z4 (rule-independent) ----
def dna_add(a, b):
    return (a + b) & 3


def dna_sub(a, b):
    return (a - b) & 3


def dna_xor(a, b):
    return a ^ b


def dna_complement(a):
    return 3 - a
