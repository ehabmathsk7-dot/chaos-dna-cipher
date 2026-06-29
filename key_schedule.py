"""
key_schedule.py — SHA-512(P) mixed with the secret K_master via HMAC, then a
SHA-512 counter-mode KDF expands seed material into the chaotic-map seeds.

Plaintext sensitivity (C1) comes from SHA-512(P); secrecy comes from mixing in
K_master (an attacker without K_master cannot reproduce the seeds).
"""
import hashlib
import hmac
import struct
import numpy as np

_TWO64 = float(1 << 64)


def sha512_image(P):
    """SHA-512 over a shape header || raw C-order bytes of the image."""
    P = np.ascontiguousarray(P, dtype=np.uint8)
    header = struct.pack(">II", P.shape[0], P.shape[1])
    h = hashlib.sha512()
    h.update(header)
    h.update(P.tobytes(order="C"))
    return h.digest()  # 64 bytes


def kdf_expand(seed_material, nbytes):
    """SHA-512 counter mode: SHA512(seed||ctr) for ctr=0,1,... truncated."""
    out = bytearray()
    ctr = 0
    while len(out) < nbytes:
        out += hashlib.sha512(seed_material + struct.pack(">I", ctr)).digest()
        ctr += 1
    return bytes(out[:nbytes])


def _u64(material, idx):
    """big-endian 8-byte slice idx -> int in [0, 2^64)."""
    off = idx * 8
    return int.from_bytes(material[off:off + 8], "big")


def derive_seeds(h_P, k_master):
    """Reproducible map seeds from h_P (auth tag) and the secret key."""
    mix = hmac.new(k_master, h_P, hashlib.sha512).digest()
    material = kdf_expand(mix, 64)  # 6*8=48 for seeds, +bytes for IV

    def unit(idx):
        u = _u64(material, idx)
        v = u / _TWO64
        return v if v > 0.0 else 2.0 ** -53

    seeds = {
        "x0_L": unit(0),
        "x0_H": unit(1),
        "y0_H": unit(2),
        "x0_T": unit(3),
        "mu": 3.6 + (_u64(material, 4) / _TWO64) * 0.4,     # (3.6, 4.0]
        "tent_r": 1.9 + (_u64(material, 5) / _TWO64) * 0.1,  # (1.9, 2.0]
        "material": material,
    }
    return seeds


def seeds_from_key(P, k_master):
    """Convenience: hash the plaintext and derive seeds in one call."""
    h_P = sha512_image(P)
    return derive_seeds(h_P, k_master), h_P
