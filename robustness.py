"""
robustness.py — channel-impairment robustness of the cipher.

All operations corrupt the CIPHERTEXT (in transit), then decryption uses the
ORIGINAL authentication tag h_P (the channel damages C, not the tag). Recovery
quality is measured by PSNR and SSIM against the original plaintext.

Note: the deep ciphertext-feedback makes the running state S(k) a XOR of all
prior ciphertext bytes, so a single corrupted byte at flat position j perturbs
every decrypted pixel with index > j. Robustness is therefore intentionally
limited — a deliberate trade-off for CPA strength (see the paper).
"""
import numpy as np
from skimage.metrics import peak_signal_noise_ratio, structural_similarity


def add_gaussian_noise(C, var, rng=None):
    """Add zero-mean Gaussian noise of variance `var` (on the [0,1] scale)."""
    rng = np.random.default_rng(0) if rng is None else rng
    sigma = np.sqrt(var) * 255.0
    noisy = C.astype(np.float64) + rng.normal(0.0, sigma, C.shape)
    return np.clip(noisy, 0, 255).astype(np.uint8)


def add_salt_pepper(C, density, rng=None):
    """Flip a fraction `density` of bytes to 0 or 255 (half each)."""
    rng = np.random.default_rng(1) if rng is None else rng
    out = C.copy()
    r = rng.random(C.shape)
    out[r < density / 2.0] = 0
    out[r >= 1.0 - density / 2.0] = 255
    return out


def crop_block(C, fraction, corner="tl"):
    """Zero a contiguous square block of area ~`fraction` of the image."""
    out = C.copy()
    H, W = C.shape
    side = int(round(np.sqrt(fraction) * np.sqrt(H * W)))
    side = min(side, H, W)
    if corner == "tl":
        r0, c0 = 0, 0
    elif corner == "br":
        r0, c0 = H - side, W - side
    else:  # center
        r0, c0 = (H - side) // 2, (W - side) // 2
    out[r0:r0 + side, c0:c0 + side] = 0
    return out


def psnr(A, B):
    return float(peak_signal_noise_ratio(A.astype(np.uint8), B.astype(np.uint8), data_range=255))


def ssim(A, B):
    return float(structural_similarity(A.astype(np.uint8), B.astype(np.uint8), data_range=255))
