"""
cipher.py — encrypt/decrypt orchestration.

ENCRYPT:  P --SHA512+Kmaster--> seeds --Henon permute--> P' --deep feedback
          diffusion--> C (+ auth tag h_P)
DECRYPT:  exact inverse, using the stored h_P to reproduce the seeds.

Pure symmetric key: only K_master is secret; h_P travels as an authentication
tag (it is a hash of the plaintext, not key material).
"""
import numpy as np
from key_schedule import seeds_from_key, derive_seeds
from permutation import build_permutation, apply_perm, invert_perm
from diffusion import diffuse, undiffuse


def derive_iv(seeds):
    """Fixed, key-derived IV byte (byte 48 of the KDF material)."""
    return seeds["material"][48]


def encrypt(P, k_master, block_size=0):
    """P: uint8[H,W], k_master: bytes -> (C: uint8[H,W], h_P: bytes).

    block_size=0 = strict whole-image feedback (default, maximal CPA resistance).
    block_size>0 = block-confined feedback (tunable robustness, weaker per-block
    feedback depth)."""
    assert P.dtype == np.uint8, "plaintext must be uint8"
    H, W = P.shape
    seeds, h_P = seeds_from_key(P, k_master)
    iv = derive_iv(seeds)

    perm = build_permutation(seeds["x0_H"], seeds["y0_H"], H, W)
    flat = P.reshape(-1)
    p_perm = apply_perm(flat, perm)

    c_flat = diffuse(p_perm, seeds, iv, block_size)
    C = c_flat.reshape(H, W)
    assert C.dtype == np.uint8
    return C, h_P


def decrypt(C, k_master, h_P, block_size=0):
    """C: uint8[H,W], k_master: bytes, h_P: bytes -> P: uint8[H,W].
    block_size must match the value used during encryption."""
    assert C.dtype == np.uint8, "ciphertext must be uint8"
    H, W = C.shape
    seeds = derive_seeds(h_P, k_master)
    iv = derive_iv(seeds)

    perm = build_permutation(seeds["x0_H"], seeds["y0_H"], H, W)
    c_flat = C.reshape(-1)

    p_perm = undiffuse(c_flat, seeds, iv, block_size)
    flat = invert_perm(p_perm, perm)
    P = flat.reshape(H, W)
    assert P.dtype == np.uint8
    return P
