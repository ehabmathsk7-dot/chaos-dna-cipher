"""
test_cipher.py — pytest suite. GATE = lossless round-trip first.
Run:  cd code/python ;  python -m pytest tests -q
"""
import os
import sys
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))  # code/python on path

import dna
from cipher import encrypt, decrypt
from key_schedule import seeds_from_key, derive_seeds
from permutation import build_permutation, apply_perm, invert_perm

K = bytes(range(32))
ROOT = os.path.dirname(os.path.dirname(HERE))


def _imgs():
    rng = np.random.default_rng(0)
    cases = {
        "random_64": rng.integers(0, 256, (64, 64), dtype=np.uint8),
        "random_100x80": rng.integers(0, 256, (100, 80), dtype=np.uint8),
        "allzero_48": np.zeros((48, 48), dtype=np.uint8),
        "all255_48": np.full((48, 48), 255, dtype=np.uint8),
    }
    for name in ["allzero_256.png", "all255_256.png"]:
        p = os.path.join(ROOT, "data", "special", name)
        if os.path.isfile(p):
            from PIL import Image
            cases[name] = np.array(Image.open(p).convert("L"), dtype=np.uint8)
    return cases


# 0. GATE -----------------------------------------------------------------
def test_gate_lossless_roundtrip():
    for name, P in _imgs().items():
        C, tag = encrypt(P, K)
        P2 = decrypt(C, K, tag)
        assert np.array_equal(P, P2), f"lossless FAILED on {name}"
        assert C.dtype == np.uint8 and P2.dtype == np.uint8


# 1. DNA ------------------------------------------------------------------
def test_dna_encode_decode_identity():
    for r in range(1, 9):
        for p in range(256):
            assert dna.decode_pixel_scalar(dna.encode_pixel_scalar(p, r), r) == p


def test_dna_algebra():
    assert all(dna.dna_sub(dna.dna_add(m, k), k) == m for m in range(4) for k in range(4))
    assert all(dna.dna_xor(dna.dna_xor(a, b), b) == a for a in range(4) for b in range(4))
    assert all(dna.dna_complement(dna.dna_complement(a)) == a for a in range(4))


def test_dna_tables_match_paper():
    # rule 1 encode 00,01,10,11 -> A,G,C,T  (A=0,T=1,C=2,G=3)
    assert [int(dna.ENC[1, c]) for c in range(4)] == [0, 3, 2, 1]
    assert [int(dna.ENC[8, c]) for c in range(4)] == [3, 0, 1, 2]


# 2. Permutation ----------------------------------------------------------
def test_permutation_inverse():
    perm = build_permutation(0.3137, 0.7251, 20, 13)
    assert sorted(perm.tolist()) == list(range(260))
    flat = np.arange(260, dtype=np.uint8)
    assert np.array_equal(invert_perm(apply_perm(flat, perm), perm), flat)


# 3. Determinism ----------------------------------------------------------
def test_determinism():
    P = _imgs()["random_64"]
    C1, t1 = encrypt(P, K)
    C2, t2 = encrypt(P, K)
    assert np.array_equal(C1, C2) and t1 == t2
    s1 = derive_seeds(t1, K)
    s2, _ = seeds_from_key(P, K)
    assert s1["mu"] == s2["mu"] and s1["x0_L"] == s2["x0_L"]


# 4. Integer path ---------------------------------------------------------
def test_integer_path_dtypes():
    P = _imgs()["random_100x80"]
    C, tag = encrypt(P, K)
    assert C.dtype == np.uint8
    assert decrypt(C, K, tag).dtype == np.uint8


# 5. Plaintext sensitivity ------------------------------------------------
def test_plaintext_sensitivity():
    P = _imgs()["random_64"].copy()
    C1, _ = encrypt(P, K)
    P2 = P.copy(); P2[0, 0] ^= 1
    C2, _ = encrypt(P2, K)
    npcr = 100.0 * np.mean(C1 != C2)
    assert npcr > 99.0, f"NPCR too low: {npcr}"


# 6. Key sensitivity ------------------------------------------------------
def test_key_sensitivity():
    P = _imgs()["random_64"]
    C1, _ = encrypt(P, K)
    K2 = bytearray(K); K2[0] ^= 1
    C2, _ = encrypt(P, bytes(K2))
    npcr = 100.0 * np.mean(C1 != C2)
    assert npcr > 99.0, f"key-sensitivity NPCR too low: {npcr}"


if __name__ == "__main__":
    import pytest
    raise SystemExit(pytest.main([__file__, "-q"]))
