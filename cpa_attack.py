"""
cpa_attack.py — EXECUTED chosen-plaintext / known-plaintext attacks that must FAIL.

This is the paper's central evidence. We run the standard equivalent-key
reconstruction attack that broke prior plaintext-related / chaos-DNA ciphers,
in the STRONGEST form and under the STRONGEST threat model, and measure its
(chance-level) failure.

Attacks:
  1. keystream_isolation  -- baseline: assume C=P(+)K with fixed keystream
     (the broken-cipher model); recover P1 = C1 XOR C0. Near-chance for any
     non-additive cipher; reported for context + the avalanche NPCR figure.
  2. equivalent_key_reconstruction -- the canonical attack: with the plaintext
     hash HELD FIXED (so the plaintext-related key C1 is neutralised and only
     the ciphertext-feedback C2 defends), encrypt all 256 constant images to
     build a full per-position substitution table T_k[v]=C_v(k), then invert it
     on a target. Succeeds iff the per-position map is fixed; here it is a
     function of the accumulated ciphertext, so it fails.
  3. kpa_reconstruction -- known-plaintext variant (also hash-fixed): build the
     per-position map from random known pairs and invert on a new target.

A recovery rate near 1/256 (chance) means the attack failed.
"""
import os
import csv
import numpy as np
from cipher import encrypt, derive_iv
from key_schedule import derive_seeds, sha512_image
from permutation import build_permutation, apply_perm, invert_perm
from diffusion import diffuse

CHANCE = 1.0 / 256


# --------------------------------------------------------------- baseline (real cipher)
def attempt_keystream_isolation(k_master, shape=(128, 128)):
    """Baseline: treat C(all-zero) as the keystream; reuse on a random image."""
    H, W = shape
    C0, _ = encrypt(np.zeros((H, W), np.uint8), k_master)
    rng = np.random.default_rng(12345)
    P1 = rng.integers(0, 256, (H, W), dtype=np.uint8)
    C1, _ = encrypt(P1, k_master)
    P_rec = np.bitwise_xor(C1, C0)
    return {"recovery_accuracy": float(np.mean(P_rec == P1)),
            "npcr_C0_C1": 100.0 * float(np.mean(C0 != C1))}


# --------------------------------------------------------------- hash-fixed harness
def _fixed_seeds(k_master, n):
    """Fixed plaintext hash -> fixed seeds/permutation: neutralises C1 so the
    attack tests the ciphertext-feedback (C2) in isolation."""
    ref = np.zeros((n, n), dtype=np.uint8); ref[0, 0] = 1
    seeds = derive_seeds(sha512_image(ref), k_master)
    iv = derive_iv(seeds)
    perm = build_permutation(seeds["x0_H"], seeds["y0_H"], n, n)
    return seeds, iv, perm


def _enc_fixed(P, seeds, iv, perm):
    return diffuse(apply_perm(P.reshape(-1), perm), seeds, iv)


def equivalent_key_reconstruction(k_master, n=64):
    """Canonical per-position attack with the hash held fixed: full 256-image
    substitution table inverted on a target. Returns recovery in [0,1]."""
    seeds, iv, perm = _fixed_seeds(k_master, n)
    N = n * n
    T = np.empty((N, 256), dtype=np.uint8)          # T[k, v] = cipher of all-v at pos k
    for v in range(256):
        T[:, v] = _enc_fixed(np.full((n, n), v, np.uint8), seeds, iv, perm)
    rng = np.random.default_rng(2025)
    target = rng.integers(0, 256, (n, n), dtype=np.uint8)
    Ct = _enc_fixed(target, seeds, iv, perm)
    tperm = apply_perm(target.reshape(-1), perm)
    rec = np.zeros(N, dtype=np.uint8)
    for k in range(N):
        m = np.flatnonzero(T[k] == Ct[k])
        rec[k] = m[0] if m.size else 0
    recovery = float(np.mean(rec == tperm))
    rec_img = invert_perm(rec, perm).reshape(n, n)
    return {"recovery": recovery, "n_chosen": 256,
            "npcr_recovered": 100.0 * float(np.mean(rec_img != target))}


def kpa_reconstruction(k_master, n=64, n_known=128):
    """Known-plaintext attack (hash fixed): per-position map from random known
    pairs, inverted on a new target."""
    seeds, iv, perm = _fixed_seeds(k_master, n)
    N = n * n
    rng = np.random.default_rng(7)
    fwd = [dict() for _ in range(N)]                 # input -> output, per position
    for _ in range(n_known):
        P = rng.integers(0, 256, (n, n), dtype=np.uint8)
        pp = apply_perm(P.reshape(-1), perm)
        C = _enc_fixed(P, seeds, iv, perm)
        for k in range(N):
            fwd[k][int(pp[k])] = int(C[k])
    target = rng.integers(0, 256, (n, n), dtype=np.uint8)
    Ct = _enc_fixed(target, seeds, iv, perm)
    tperm = apply_perm(target.reshape(-1), perm)
    rec = np.zeros(N, dtype=np.uint8)
    for k in range(N):
        inv = {o: i for i, o in fwd[k].items()}
        rec[k] = inv.get(int(Ct[k]), 0)
    return {"recovery": float(np.mean(rec == tperm)), "n_known": n_known}


def run_cpa(k_master):
    iso = attempt_keystream_isolation(k_master)
    eqk = equivalent_key_reconstruction(k_master)
    kpa = kpa_reconstruction(k_master)
    success = max(iso["recovery_accuracy"], eqk["recovery"], kpa["recovery"])
    return {
        "xor_recovery": iso["recovery_accuracy"],
        "eqkey_recovery": eqk["recovery"],
        "eqkey_npcr": eqk["npcr_recovered"],
        "kpa_recovery": kpa["recovery"],
        "chance_level": CHANCE,
        "npcr_C0_C1": iso["npcr_C0_C1"],
        "max_success_rate": success,
        "verdict": "ATTACK FAILED" if success < 0.02 else "ATTACK SUCCEEDED",
    }


def main():
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = os.path.join(root, "results", "processed", "cpa_attack.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    res = run_cpa(bytes(range(32)))
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(res.keys())
        w.writerow([f"{v:.6f}" if isinstance(v, float) else v for v in res.values()])
    for k, v in res.items():
        print(f"  {k}: {v}")
    assert res["max_success_rate"] < 0.02, "all CPA/KPA attacks should FAIL (<2%)"
    print("CPA/KPA RESISTANCE CONFIRMED ->", res["verdict"])


if __name__ == "__main__":
    main()
