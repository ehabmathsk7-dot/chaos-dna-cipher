"""
nist_batch.py — NIST SP 800-22 Section 4 batch aggregation.

Generates m >= 55 INDEPENDENT 1,000,000-bit sequences from the cipher output
(each sequence uses a distinct K_master AND a distinct plaintext RNG seed for
independence; both are deterministic functions of the sequence index for
reproducibility), then for every test (and every sub-state of the multi-value
tests) computes:

  * proportion of sequences passing      (Section 4.2.1, with NIST CI)
  * uniformity of the p-values P_T = igamc(9/2, chi2/2)   (Section 4.2.2)

Reuses the vendored batch_test.py core (_run_all / _proportion_analysis /
_uniformity_analysis) and parallelises across sequences with multiprocessing.

Output: results/processed/nist_batch.csv
        columns: test_name, proportion_pass, proportion_CI_low, uniformity_PT, verdict
Run:    python nist_batch.py            # m = 55
        python nist_batch.py --m 60     # more sequences
        python nist_batch.py --procs 8  # cap worker processes
"""
import os
import sys
import csv
import argparse
import hashlib
from math import sqrt
import multiprocessing as mp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "thirdparty", "nist"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
import batch_test as BT          # vendored NIST Section-4 core
from cipher import encrypt

NBITS = 1_000_000
NBYTES = NBITS // 8              # 125000 bytes per sequence
MASTER = b"chaos-dna-nist-batch-v1"
ALPHA = BT.ALPHA                 # 0.01
UNIF_THRESH = BT.UNIFORMITY_THRESHOLD  # 0.0001


def key_for(i):
    """Deterministic, independent 32-byte K_master for sequence i."""
    return hashlib.sha256(MASTER + i.to_bytes(4, "big")).digest()


def bits_for(i, nbits=NBITS):
    """1,000,000 cipher-output bits for sequence i (fixed seed -> reproducible)."""
    rng = np.random.default_rng(i)
    need = (nbits + 7) // 8
    k = key_for(i)
    buf = bytearray()
    while len(buf) < need:
        P = rng.integers(0, 256, (256, 256), dtype=np.uint8)
        C, _ = encrypt(P, k)
        buf += C.tobytes()
    bits = "".join(f"{b:08b}" for b in buf[:need])
    assert len(bits) == nbits and set(bits) <= {"0", "1"}
    return bits


def worker(i):
    """Generate sequence i and run all 15 tests -> {test_name: p or None}."""
    return BT._run_all(bits_for(i))


def aggregate(all_results, m):
    """Per test/sub-state: proportion, CI low, uniformity P_T, verdict."""
    acc = {}
    order = []
    for r in all_results:
        for name, p in r.items():
            if name not in acc:
                acc[name] = []
                order.append(name)
            acc[name].append(p)

    rows = []
    for name in order:
        pv = acc[name]
        proportion, m_eff, prop_status = BT._proportion_analysis(pv)
        p_T, unif_status = BT._uniformity_analysis(pv)
        ci_low = (1 - ALPHA) - 3 * sqrt(ALPHA * (1 - ALPHA) / m_eff) if m_eff else None
        if prop_status == "PASS" and unif_status == "PASS":
            verdict = "PASS"
        elif "SKIP" in (prop_status, unif_status):
            verdict = "SKIP"
        else:
            verdict = "FAIL"
        rows.append({
            "test_name": name,
            "proportion_pass": proportion,
            "proportion_CI_low": ci_low,
            "uniformity_PT": p_T,
            "m_eff": m_eff,
            "prop_status": prop_status,
            "unif_status": unif_status,
            "verdict": verdict,
        })
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--m", type=int, default=55, help="number of sequences (>=55)")
    ap.add_argument("--procs", type=int, default=0, help="worker processes (0=auto)")
    args = ap.parse_args()
    m = max(55, args.m)
    nproc = args.procs or max(1, (os.cpu_count() or 2) - 1)

    margin = 3 * sqrt(ALPHA * (1 - ALPHA) / m)
    print(f"NIST SP 800-22 batch: m={m} sequences x {NBITS:,} bits, {nproc} procs")
    print(f"Acceptable proportion range (full m): "
          f"[{(1-ALPHA)-margin:.4f}, {min(1.0,(1-ALPHA)+margin):.4f}]  "
          f"uniformity P_T >= {UNIF_THRESH}")
    print("Generating + testing (this runs in parallel) ...")

    with mp.Pool(nproc) as pool:
        all_results = pool.map(worker, range(m))

    rows = aggregate(all_results, m)

    out = os.path.join(ROOT, "results", "processed", "nist_batch.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["test_name", "proportion_pass", "proportion_CI_low",
                    "uniformity_PT", "verdict"])
        for r in rows:
            w.writerow([
                r["test_name"],
                "" if r["proportion_pass"] is None else f"{r['proportion_pass']:.4f}",
                "" if r["proportion_CI_low"] is None else f"{r['proportion_CI_low']:.4f}",
                "" if r["uniformity_PT"] is None else f"{r['uniformity_PT']:.6f}",
                r["verdict"],
            ])

    # final table
    nw = 30
    print("\n" + f'{"Test":<{nw}}{"m":>4}{"Prop.":>8}{"CI_low":>8}'
          f'{"Unif.P_T":>11}{"Verdict":>9}')
    print("-" * (nw + 40))
    npass = ntot = 0
    for r in rows:
        ntot += 1
        npass += r["verdict"] == "PASS"
        prop = "  N/A" if r["proportion_pass"] is None else f"{r['proportion_pass']:.4f}"
        cil = "  N/A" if r["proportion_CI_low"] is None else f"{r['proportion_CI_low']:.4f}"
        pt = "    N/A" if r["uniformity_PT"] is None else f"{r['uniformity_PT']:.6f}"
        print(f'{r["test_name"]:<{nw}}{r["m_eff"]:>4}{prop:>8}{cil:>8}{pt:>11}{r["verdict"]:>9}')
    print("-" * (nw + 40))
    print(f"RESULT: {npass}/{ntot} tests/sub-states PASS both criteria")
    print("wrote", os.path.relpath(out, ROOT))
    if npass == ntot:
        print(">>> ALL NIST SP 800-22 TESTS PASS (proportion + uniformity) <<<")


if __name__ == "__main__":
    main()
