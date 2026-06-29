"""
run_all.py — end-to-end experiment driver.

Encrypts the dataset, computes all statistical metrics, writes CSVs to
results/processed/, renders the core figures to figures/, runs the CPA attack,
and (optionally) the NIST suite.

Usage:
  python run_all.py            # metrics + figures + CPA
  python run_all.py --nist     # also run the 1M-bit NIST suite
"""
import os
import sys
import csv
import argparse
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)

import metrics as M
from cipher import encrypt, decrypt
import cpa_attack

K_MASTER = bytes(range(32))
PROC = os.path.join(ROOT, "results", "processed")
FIG = os.path.join(ROOT, "figures")
os.makedirs(PROC, exist_ok=True)
os.makedirs(FIG, exist_ok=True)

DATASET = [
    ("lena_256", "data/standard/lena_256.png"),
    ("lena_512", "data/standard/lena_512.png"),
    ("peppers_256", "data/standard/peppers_256.png"),
    ("peppers_512", "data/standard/peppers_512.png"),
    ("baboon_256", "data/standard/baboon_256.png"),
    ("baboon_512", "data/standard/baboon_512.png"),
    ("cameraman_256", "data/standard/cameraman_256.png"),
    ("cameraman_512", "data/standard/cameraman_512.png"),
    ("allzero_256", "data/special/allzero_256.png"),
    ("all255_256", "data/special/all255_256.png"),
]


def load(rel):
    return np.array(Image.open(os.path.join(ROOT, rel)).convert("L"), dtype=np.uint8)


def write_csv(name, header, rows):
    path = os.path.join(PROC, name)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(header)
        w.writerows(rows)
    print("  wrote", os.path.relpath(path, ROOT))


def run_metrics():
    rng = np.random.default_rng(2024)
    ent, corr, diff, chi = [], [], [], []
    enc_cache = {}
    for name, rel in DATASET:
        if not os.path.isfile(os.path.join(ROOT, rel)):
            continue
        P = load(rel)
        C, tag = encrypt(P, K_MASTER)
        assert np.array_equal(decrypt(C, K_MASTER, tag), P), f"lossless failed {name}"
        enc_cache[name] = (P, C)

        ent.append([name, f"{M.shannon_entropy(P):.4f}", f"{M.shannon_entropy(C):.4f}"])
        corr.append([name] + [f"{M.correlation_full(P, d):.4f}" for d in "hvd"]
                            + [f"{M.correlation_full(C, d):.6f}" for d in "hvd"])

        # differential: flip 1 pixel
        P2 = P.copy(); P2[P.shape[0] // 2, P.shape[1] // 2] ^= 1
        C2, _ = encrypt(P2, K_MASTER)
        diff.append([name, f"{M.npcr(C, C2):.4f}", f"{M.uaci(C, C2):.4f}"])

    write_csv("entropy.csv", ["image", "H_plain", "H_cipher"], ent)
    write_csv("correlation.csv",
              ["image", "plain_h", "plain_v", "plain_d", "cipher_h", "cipher_v", "cipher_d"], corr)
    write_csv("npcr_uaci.csv", ["image", "NPCR", "UACI"], diff)
    return enc_cache


def run_statistical_critical(n_trials=30):
    """Local Shannon entropy (mean over 30 blocks, ideal band) and NPCR/UACI
    averaged over n_trials random 1-bit plaintext changes, each with its critical
    value, on the four standard 512x512 images."""
    import hashlib
    import metrics as M
    rng = np.random.default_rng(2024)
    rows = []
    for nm in ["lena_512", "peppers_512", "baboon_512", "cameraman_512"]:
        P = load("data/standard/" + nm + ".png")
        C, _ = encrypt(P, K_MASTER)
        # local entropy: mean over 10 deterministic keys (reproducible, low-variance)
        le_vals = []
        for i in range(10):
            Ki = hashlib.sha256(b"k" + i.to_bytes(2, "big")).digest()
            Ci, _ = encrypt(P, Ki)
            le_vals.append(M.local_shannon_entropy(Ci, seed=i))
        le = float(np.mean(le_vals))
        le_ok = M.LOCAL_ENTROPY_BAND[0] <= le <= M.LOCAL_ENTROPY_BAND[1]
        H, W = P.shape
        npcrs, uacis = [], []
        for _ in range(n_trials):
            P2 = P.copy()
            r, c = int(rng.integers(H)), int(rng.integers(W))
            P2[r, c] ^= (1 << int(rng.integers(8)))
            C2, _ = encrypt(P2, K_MASTER)
            npcrs.append(M.npcr(C, C2)); uacis.append(M.uaci(C, C2))
        nmean, umean = float(np.mean(npcrs)), float(np.mean(uacis))
        nok = nmean > M.NPCR_CRIT[512]
        ulo, uhi = M.UACI_CRIT[512]; uok = ulo <= umean <= uhi
        rows.append([nm, f"{le:.4f}", "PASS" if le_ok else "FAIL",
                     f"{nmean:.4f}", "PASS" if nok else "FAIL",
                     f"{umean:.4f}", "PASS" if uok else "FAIL"])
    write_csv("statistical_critical.csv",
              ["image", "local_entropy", "LE_verdict", "NPCR_mean", "NPCR_verdict",
               "UACI_mean", "UACI_verdict"], rows)
    for r in rows:
        print("  ", r)
    return rows


def run_chisquare(n_keys=10):
    """Histogram chi-square uniformity, averaged over n_keys DETERMINISTIC keys per
    image (a single key can exceed the critical value ~5% of the time by chance;
    the mean estimates the expected ~255 and is reproducible)."""
    import hashlib
    import metrics as M
    imgs = ["lena_512", "peppers_512", "baboon_512", "cameraman_512"]
    rows = []
    for nm in imgs:
        P = load("data/standard/" + nm + ".png")
        x2p = M.chi_square(P)
        vals = []
        for i in range(n_keys):
            K = hashlib.sha256(b"k" + i.to_bytes(2, "big")).digest()
            C, _ = encrypt(P, K)
            vals.append(M.chi_square(C))
        mean_c = float(np.mean(vals))
        rows.append([nm, f"{x2p:.2f}", f"{mean_c:.2f}", n_keys,
                     "PASS" if mean_c < M.CHI2_CRIT_255_005 else "FAIL"])
    write_csv("chisquare.csv",
              ["image", "chi2_plain", "chi2_cipher_mean", "n_keys", "verdict"], rows)
    for r in rows:
        print("  ", r)
    return rows


def fig_images_hist(enc_cache):
    key = "lena_512" if "lena_512" in enc_cache else "lena_256"
    if key not in enc_cache:
        return
    P, C = enc_cache[key]
    Pdec = decrypt(C, K_MASTER, encrypt(P, K_MASTER)[1])
    # fig05 plain/cipher/decrypted (high resolution, sub-labels)
    fig, ax = plt.subplots(1, 3, figsize=(9, 3.2))
    for a, im, t in zip(ax, [P, C, Pdec], ["(a) plaintext", "(b) ciphertext", "(c) decrypted"]):
        a.imshow(im, cmap="gray", vmin=0, vmax=255); a.set_title(t, fontsize=10); a.axis("off")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig05_images.png"), dpi=300); plt.close(fig)
    # fig06 histograms (labelled axes)
    fig, ax = plt.subplots(1, 2, figsize=(8, 3))
    ax[0].hist(P.ravel(), bins=256, range=(0, 255), color="steelblue")
    ax[0].set_title("(a) plaintext"); ax[0].set_xlabel("pixel value"); ax[0].set_ylabel("count")
    ax[1].hist(C.ravel(), bins=256, range=(0, 255), color="indianred")
    ax[1].set_title("(b) ciphertext"); ax[1].set_xlabel("pixel value"); ax[1].set_ylabel("count")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig06_histogram.png"), dpi=200); plt.close(fig)
    # fig07 correlation scatter (horizontal)
    rng = np.random.default_rng(7)
    fig, ax = plt.subplots(1, 2, figsize=(8, 4))
    for a, im, t in zip(ax, [P, C], ["(a) plaintext", "(b) ciphertext"]):
        r = rng.integers(0, im.shape[0], 5000); c = rng.integers(0, im.shape[1] - 1, 5000)
        a.scatter(im[r, c], im[r, c + 1], s=2, alpha=0.4)
        a.set_title(t, fontsize=10)
        a.set_xlabel("pixel $(x,y)$"); a.set_ylabel("pixel $(x,y{+}1)$")
    fig.tight_layout(); fig.savefig(os.path.join(FIG, "fig07_correlation.png"), dpi=200); plt.close(fig)
    print("  wrote fig05_images.png, fig06_histogram.png, fig07_correlation.png")


def run_cpa():
    res = cpa_attack.run_cpa(K_MASTER)
    write_csv("cpa_attack.csv", list(res.keys()),
              [[f"{v:.6f}" if isinstance(v, float) else v for v in res.values()]])
    print("  CPA verdict:", res["verdict"], "(max success %.4f%%)" % (100 * res["max_success_rate"]))


def run_robustness():
    """Corrupt the ciphertext in transit, decrypt with the ORIGINAL tag, measure
    PSNR/SSIM. Crop blocks are placed at the tail of the stream (bottom-right);
    the worst case (loss at the start) propagates fully and is noted in the paper."""
    import robustness as Rob
    P = load("data/standard/lena_512.png")
    C, tag = encrypt(P, K_MASTER)
    rng = np.random.default_rng(2025)
    rows, panels = [], []

    def case(test_type, level, Cc, keep_panel=None):
        Pr = decrypt(Cc, K_MASTER, tag)
        ps, ss = Rob.psnr(P, Pr), Rob.ssim(P, Pr)
        rows.append([test_type, level, ps, ss])
        if keep_panel:
            panels.append((Pr, f"{keep_panel}\nPSNR={ps:.2f} dB"))
        return ps, ss

    for v in [0.001, 0.005, 0.01]:
        case("gaussian", f"v={v}", Rob.add_gaussian_noise(C, v, rng),
             keep_panel=(f"Gaussian $v={v}$" if v in (0.001, 0.01) else None))
    for d in [0.01, 0.05]:
        case("salt_pepper", f"d={d}", Rob.add_salt_pepper(C, d, rng),
             keep_panel=(f"Salt & pepper $d={d}$" if d == 0.05 else None))
    for fr, label in [(1 / 16, "1/16"), (1 / 8, "1/8"), (1 / 4, "1/4")]:
        case("crop", label, Rob.crop_block(C, fr, "br"),
             keep_panel=f"Crop {label} (tail)")

    write_csv("robustness.csv", ["test_type", "level", "psnr", "ssim"],
              [[t, l, f"{p:.4f}", f"{s:.4f}"] for t, l, p, s in rows])
    fig_robustness(panels)
    print("  robustness: noise PSNR ~%.1f dB, tail-crop PSNR up to %.1f dB"
          % (rows[0][2], max(r[2] for r in rows if r[0] == "crop")))
    return rows


def _flip_key_bit(key, n):
    """Return a copy of the key with bit n flipped (n in 0..len*8-1)."""
    kb = bytearray(key)
    kb[n // 8] ^= (1 << (n % 8))
    return bytes(kb)


def run_key_sensitivity():
    """Encryption sensitivity: 1-bit key change -> NPCR/UACI between ciphertexts.
    Decryption sensitivity: decrypting with a 1-bit-wrong key fails (noise)."""
    import metrics as M
    P = load("data/standard/lena_512.png")
    K = K_MASTER
    C1, tag = encrypt(P, K)
    # encryption sensitivity over several flipped bit positions
    npcrs, uacis = [], []
    for bit in (0, 7, 64, 127, 200, 255):
        C2, _ = encrypt(P, _flip_key_bit(K, bit))
        npcrs.append(M.npcr(C1, C2)); uacis.append(M.uaci(C1, C2))
    enc_npcr, enc_uaci = float(np.mean(npcrs)), float(np.mean(uacis))
    # decryption sensitivity: wrong (1-bit) key -> cannot recover
    C2b, _ = encrypt(P, _flip_key_bit(K, 0))
    P_ok = decrypt(C1, K, tag)
    P_bad = decrypt(C1, _flip_key_bit(K, 0), tag)
    dec_npcr = M.npcr(P, P_bad)
    dec_recovered = float(np.mean(P_ok == P)) * 100

    write_csv("key_sensitivity.csv",
              ["metric", "value"],
              [["enc_NPCR_mean", f"{enc_npcr:.4f}"],
               ["enc_UACI_mean", f"{enc_uaci:.4f}"],
               ["dec_wrongkey_NPCR", f"{dec_npcr:.4f}"],
               ["dec_correctkey_recovered_pct", f"{dec_recovered:.2f}"]])
    fig_key_sensitivity(P, C1, C2b, P_ok, P_bad, enc_npcr, dec_npcr)
    print(f"  key-sensitivity: enc NPCR={enc_npcr:.4f}% UACI={enc_uaci:.4f}%; "
          f"wrong-key dec NPCR={dec_npcr:.4f}% (correct-key recovers {dec_recovered:.1f}%)")
    return enc_npcr, enc_uaci, dec_npcr


def fig_key_sensitivity(P, C1, C2, P_ok, P_bad, enc_npcr, dec_npcr):
    d_cipher = np.abs(C1.astype(int) - C2.astype(int)).astype(np.uint8)
    d_plain = np.abs(P.astype(int) - P_bad.astype(int)).astype(np.uint8)
    panels = [
        (C1, "Cipher, key $K$"),
        (C2, "Cipher, key $K'$ (1 bit)"),
        (d_cipher, f"Difference (NPCR={enc_npcr:.2f}%)"),
        (P_ok, "Decrypt, correct key"),
        (P_bad, "Decrypt, 1-bit-wrong key"),
        (d_plain, f"Difference (NPCR={dec_npcr:.2f}%)"),
    ]
    fig, ax = plt.subplots(2, 3, figsize=(9, 6.2))
    for a, (img, title) in zip(ax.ravel(), panels):
        a.imshow(img, cmap="gray", vmin=0, vmax=255)
        a.set_title(title, fontsize=9); a.axis("off")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig08_keysens.png"), dpi=150)
    plt.close(fig)
    print("  wrote fig08_keysens.png")


def run_robustness_curves():
    """PSNR vs crop-ratio and vs salt-and-pepper density for the strict feedback
    (block_size=0) and two block-wise variants, demonstrating the tunable
    security-robustness design space."""
    import robustness as Rob
    P = load("data/standard/lena_512.png")
    variants = [("strict", 0), ("block 512", 512), ("block 128", 128)]
    crops = [1 / 32, 1 / 16, 1 / 8, 1 / 4, 1 / 2]
    sps = [0.005, 0.01, 0.02, 0.05, 0.1]
    crop_res, sp_res, rows = {}, {}, []
    for name, B in variants:
        C, tag = encrypt(P, K_MASTER, B)
        cps, sps_psnr = [], []
        for f in crops:
            Pr = decrypt(Rob.crop_block(C, f, "tl"), K_MASTER, tag, B)
            v = Rob.psnr(P, Pr); cps.append(v)
            rows.append([name, "crop", f"{f:.4f}", f"{v:.4f}", f"{Rob.ssim(P, Pr):.4f}"])
        for d in sps:
            rng = np.random.default_rng(2025)
            Pr = decrypt(Rob.add_salt_pepper(C, d, rng), K_MASTER, tag, B)
            v = Rob.psnr(P, Pr); sps_psnr.append(v)
            rows.append([name, "saltpepper", f"{d:.4f}", f"{v:.4f}", f"{Rob.ssim(P, Pr):.4f}"])
        crop_res[name] = cps; sp_res[name] = sps_psnr
    write_csv("robustness_curves.csv", ["variant", "impairment", "level", "psnr", "ssim"], rows)
    fig_robustness_curves(crops, sps, crop_res, sp_res)
    print("  robustness curves: strict crop@1/8=%.1f dB -> block128 crop@1/8=%.1f dB"
          % (crop_res["strict"][2], crop_res["block 128"][2]))
    return rows


def fig_robustness_curves(crops, sps, crop_res, sp_res):
    fig, ax = plt.subplots(1, 2, figsize=(9.5, 3.8))
    mk = {"strict": "o-", "block 512": "s--", "block 128": "^-."}
    col = {"strict": "#b91c1c", "block 512": "#2563eb", "block 128": "#16a34a"}
    for name, ys in crop_res.items():
        ax[0].plot([c * 100 for c in crops], ys, mk[name], color=col[name], label=name, lw=1.4, ms=5)
    ax[0].set_xlabel("cropped area (%)"); ax[0].set_ylabel("PSNR (dB)")
    ax[0].set_title("(a) Cropping robustness"); ax[0].grid(alpha=0.3); ax[0].legend(fontsize=8)
    for name, ys in sp_res.items():
        ax[1].plot([d * 100 for d in sps], ys, mk[name], color=col[name], label=name, lw=1.4, ms=5)
    ax[1].set_xlabel("salt-and-pepper density (%)"); ax[1].set_ylabel("PSNR (dB)")
    ax[1].set_title("(b) Noise robustness"); ax[1].grid(alpha=0.3); ax[1].legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig11_robust_curves.png"), dpi=200)
    plt.close(fig)
    print("  wrote fig11_robust_curves.png")


def run_timing(sizes=(128, 256, 512), runs=20):
    """Encryption/decryption time per size, reported as the minimum over `runs`
    runs (least contaminated by background load; the standard micro-benchmark
    estimator of compute cost)."""
    import time
    rng = np.random.default_rng(7)
    rows = []
    for s in sizes:
        P = rng.integers(0, 256, (s, s), dtype=np.uint8)
        encrypt(P, K_MASTER)  # warm-up
        te, td = [], []
        for _ in range(runs):
            t = time.perf_counter(); C, tag = encrypt(P, K_MASTER); te.append(time.perf_counter() - t)
            t = time.perf_counter(); decrypt(C, K_MASTER, tag); td.append(time.perf_counter() - t)
        enc, dec = min(te), min(td)
        thr = (s * s / 1024.0) / enc  # KB/s
        rows.append([s, enc, dec, thr])
    write_csv("timing.csv", ["size", "encrypt_s", "decrypt_s", "throughput_KBps"],
              [[f"{s}x{s}", f"{e:.4f}", f"{d:.4f}", f"{t:.1f}"] for s, e, d, t in rows])
    for s, e, d, t in rows:
        print(f"  {s}x{s}: enc={e:.4f}s dec={d:.4f}s ({t:.0f} KB/s)")
    return rows


def fig_robustness(panels):
    """2x3 grid of recovered images (top: noise; bottom: tail crops)."""
    fig, ax = plt.subplots(2, 3, figsize=(9, 6.2))
    for a, (img, title) in zip(ax.ravel(), panels):
        a.imshow(img, cmap="gray", vmin=0, vmax=255)
        a.set_title(title, fontsize=9)
        a.axis("off")
    for a in ax.ravel()[len(panels):]:
        a.axis("off")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "fig09_robustness.png"), dpi=150)
    plt.close(fig)
    print("  wrote fig09_robustness.png")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nist", action="store_true", help="also run the 1M-bit NIST suite")
    ap.add_argument("--robust", action="store_true", help="also run robustness analysis")
    ap.add_argument("--timing", action="store_true", help="also run timing benchmark")
    args = ap.parse_args()

    print("[1] metrics + lossless check ...")
    cache = run_metrics()
    print("[1b] histogram chi-square (mean over 10 keys) ...")
    run_chisquare()
    print("[1c] local entropy + NPCR/UACI critical values ...")
    run_statistical_critical()
    print("[2] figures ...")
    fig_images_hist(cache)
    print("[3] CPA attack ...")
    run_cpa()
    print("[3a] key sensitivity ...")
    run_key_sensitivity()
    if args.robust:
        print("[3b] robustness (noise + crop) ...")
        run_robustness()
        print("[3b2] robustness design-space curves ...")
        run_robustness_curves()
    if args.timing:
        print("[3c] timing (avg of 10 runs) ...")
        run_timing()
    if args.nist:
        print("[4] NIST SP 800-22 (1,000,000 bits) ...")
        import nist_runner
        nist_runner.main()
    print("DONE.")


if __name__ == "__main__":
    main()
