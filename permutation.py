"""
permutation.py — Henon-argsort permutation and its exact inverse.
Confusion stage: breaks spatial correlation before diffusion.
"""
import numpy as np
from chaos_maps import henon_argsort_perm


def build_permutation(x0_H, y0_H, m, n):
    """Permutation index of length m*n from the Henon map."""
    return henon_argsort_perm(x0_H, y0_H, m * n)


def apply_perm(flat, perm):
    """P'(k) = P_flat(perm(k))."""
    return flat[perm]


def invert_perm(permuted, perm):
    """Scatter back: out[perm[k]] = permuted[k]."""
    out = np.empty_like(permuted)
    out[perm] = permuted
    return out
