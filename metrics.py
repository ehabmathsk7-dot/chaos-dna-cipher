"""
metrics.py — vectorized security metrics. Cross-checked against the vendored
chaos_metrics helpers (Image-encryption-in-chaos). Grayscale uint8 throughout.
"""
import numpy as np

try:
    from skimage.feature import graycomatrix, graycoprops
    _HAVE_SKIMAGE = True
except Exception:  # pragma: no cover
    _HAVE_SKIMAGE = False


def npcr(c1, c2):
    """Number of Pixels Change Rate (%). Ideal 99.6094 for 8-bit."""
    return 100.0 * np.mean(c1 != c2)


def uaci(c1, c2):
    """Unified Average Changing Intensity (%). Ideal 33.4635 for 8-bit."""
    d = np.abs(c1.astype(np.int64) - c2.astype(np.int64))
    return 100.0 * np.mean(d / 255.0)


def shannon_entropy(img):
    """Global Shannon entropy (bits). Ideal ~8.0."""
    h = np.bincount(np.asarray(img, dtype=np.uint8).ravel(), minlength=256)
    p = h[h > 0] / img.size
    return float(-np.sum(p * np.log2(p)))


def glcm_contrast(gray_uint8):
    """Average GLCM contrast over 4 angles (d=1). Reimplemented on the array."""
    if not _HAVE_SKIMAGE:
        raise RuntimeError("scikit-image required for glcm_contrast")
    g = np.ascontiguousarray(gray_uint8, dtype=np.uint8)
    glcm = graycomatrix(g, distances=[1],
                        angles=[0, np.pi / 4, np.pi / 2, 3 * np.pi / 4],
                        levels=256, symmetric=True, normed=True)
    return float(np.mean(graycoprops(glcm, "contrast")[0]))


_DIRS = {"h": (0, 1), "v": (1, 0), "d": (1, 1)}


def correlation(img, t=3000, direction="h", rng=None):
    """Adjacent-pixel correlation coefficient. Cipher ~0, plain ~0.9+."""
    rng = np.random.default_rng() if rng is None else rng
    H, W = img.shape
    dr, dc = _DIRS[direction]
    rows = rng.integers(0, H - dr if dr else H, size=t)
    cols = rng.integers(0, W - dc if dc else W, size=t)
    x = img[rows, cols].astype(np.float64)
    y = img[rows + dr, cols + dc].astype(np.float64)
    xm, ym = x.mean(), y.mean()
    cov = np.mean((x - xm) * (y - ym))
    vx, vy = np.var(x), np.var(y)
    if vx == 0 or vy == 0:
        return 0.0
    return float(cov / np.sqrt(vx * vy))


def correlation_full(img, direction="h"):
    """Adjacent-pixel correlation over ALL adjacent pairs in the image.

    Deterministic and stable (no sampling noise); the standard choice for
    reporting cipher correlation (yields values on the order of 1e-3)."""
    dr, dc = _DIRS[direction]
    H, W = img.shape
    a = img[0:H - dr, 0:W - dc].astype(np.float64).ravel()
    b = img[dr:H, dc:W].astype(np.float64).ravel()
    am, bm = a.mean(), b.mean()
    cov = np.mean((a - am) * (b - bm))
    va, vb = np.var(a), np.var(b)
    if va == 0 or vb == 0:
        return 0.0
    return float(cov / np.sqrt(va * vb))


def chi_square(img):
    """Chi-square statistic for histogram uniformity (256 bins).

    Pass if below the alpha=0.05 critical value for 255 d.o.f. (~293.2478)."""
    h = np.bincount(np.asarray(img, dtype=np.uint8).ravel(), minlength=256)
    e = img.size / 256.0
    return float(np.sum((h - e) ** 2 / e))


CHI2_CRIT_255_005 = 293.2478  # chi-square critical value, 255 dof, alpha=0.05

# Local Shannon entropy test (Wu et al. 2013): k=30 non-overlapping random blocks
# of 1936 pixels each; the cipher passes if the mean lies in this ideal band.
LOCAL_ENTROPY_BAND = (7.901901, 7.903037)  # alpha=0.05, TB=1936, k=30
# NPCR / UACI critical values at alpha=0.05 (Wu, Noonan & Agaian 2011).
NPCR_CRIT = {256: 99.5693, 512: 99.5893}
UACI_CRIT = {256: (33.2824, 33.6447), 512: (33.3730, 33.5541)}


def local_shannon_entropy(img, n_blocks=30, block_pixels=1936, seed=0):
    """Mean Shannon entropy over n_blocks non-overlapping random blocks."""
    rng = np.random.default_rng(seed)
    flat = np.asarray(img, dtype=np.uint8).ravel()
    n_chunks = flat.size // block_pixels
    k = min(n_blocks, n_chunks)
    ents = []
    for c in rng.choice(n_chunks, size=k, replace=False):
        b = flat[c * block_pixels:(c + 1) * block_pixels]
        h = np.bincount(b, minlength=256).astype(np.float64)
        p = h[h > 0] / b.size
        ents.append(float(-np.sum(p * np.log2(p))))
    return float(np.mean(ents))


def mse(a, b):
    return float(np.mean((a.astype(np.float64) - b.astype(np.float64)) ** 2))


def psnr(a, b):
    m = mse(a, b)
    if m == 0:
        return float("inf")
    return float(20 * np.log10(255.0) - 10 * np.log10(m))


def key_sensitivity(mid, *others):
    """Mean NPCR (%) between a reference ciphertext and key-perturbed ones."""
    return float(np.mean([npcr(mid, o) for o in others]))
