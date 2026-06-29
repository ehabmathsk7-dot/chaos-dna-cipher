"""
nist_runner.py — drive the vendored pure-Python NIST SP 800-22 suite on the
cipher's output. Single-sequence (15 tests) and batch aggregation.

The vendored modules have no package structure, so we add thirdparty/nist to
sys.path. We force UTF-8 stdout (the cp1256 console raised UnicodeEncodeError).
"""
import os
import sys
import csv

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                "thirdparty", "nist"))
try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

import numpy as np
from FrequencyTest import FrequencyTest
from RunTest import RunTest
from Matrix import Matrix
from Spectral import SpectralTest
from TemplateMatching import TemplateMatching
from Universal import Universal
from Complexity import ComplexityTest
from Serial import Serial
from ApproximateEntropy import ApproximateEntropy
from CumulativeSum import CumulativeSums
from RandomExcursions import RandomExcursions


def bits_from_cipher(b):
    """bytes -> '0'/'1' string (== Tools.bytes_to_binary)."""
    return "".join(f"{x:08b}" for x in bytes(b))


def generate_stream(k_master, nbits=1_000_000, seed=0):
    """Encrypt random plaintext blocks and concatenate ciphertext bits."""
    from cipher import encrypt
    rng = np.random.default_rng(seed)
    need = (nbits + 7) // 8
    buf = bytearray()
    while len(buf) < need:
        P = rng.integers(0, 256, (256, 256), dtype=np.uint8)
        C, _ = encrypt(P, k_master)
        buf += C.tobytes()
    bits = bits_from_cipher(bytes(buf[:need]))
    assert set(bits) <= {"0", "1"}
    return bits[:nbits]


def _p(result):
    """Robust p-value extraction (== batch_test convention)."""
    if isinstance(result, (list, tuple)) and len(result) >= 3:
        return None
    p = float(result[0])
    return None if p < 0 else p


def run_all_15(bits):
    """Return dict test_name -> (p_value or None, pass_bool)."""
    R = {}

    def rec(name, p):
        R[name] = (p, (p is not None and p >= 0.01))

    rec("01_monobit", _p(FrequencyTest.monobit_test(bits)))
    rec("02_block_frequency", _p(FrequencyTest.block_frequency(bits, 128)))
    rec("03_runs", _p(RunTest.run_test(bits)))
    rec("04_longest_run", _p(RunTest.longest_one_block_test(bits)))
    rec("05_binary_matrix_rank", _p(Matrix.binary_matrix_rank_text(bits)))
    rec("06_spectral_dft", _p(SpectralTest.spectral_test(bits)))
    rec("07_non_overlapping",
        _p(TemplateMatching.non_overlapping_test(bits, template_pattern="000000001", block=8)))
    rec("08_overlapping",
        _p(TemplateMatching.overlapping_patterns(bits, pattern_size=9, block_size=1032)))
    rec("09_universal", _p(Universal.statistical_test(bits)))
    rec("10_linear_complexity",
        _p(ComplexityTest.linear_complexity_test(bits, block_size=500)))
    ser = Serial.serial_test(bits, pattern_length=16)
    rec("11_serial_1", float(ser[0][0]) if ser[0][0] >= 0 else None)
    rec("11_serial_2", float(ser[1][0]) if ser[1][0] >= 0 else None)
    rec("12_approx_entropy",
        _p(ApproximateEntropy.approximate_entropy_test(bits, pattern_length=10)))
    rec("13_cusum_forward", _p(CumulativeSums.cumulative_sums_test(bits, 0)))
    rec("14_cusum_backward", _p(CumulativeSums.cumulative_sums_test(bits, 1)))
    exc = RandomExcursions.random_excursions_test(bits)
    R["15_random_excursions"] = (None, all(float(s[3]) >= 0.01 for s in exc))
    var = RandomExcursions.variant_test(bits)
    R["15_variant"] = (None, all(float(s[3]) >= 0.01 for s in var))
    return R


def main():
    root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    out = os.path.join(root, "results", "processed", "nist_results.csv")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    k_master = bytes(range(32))
    print("Generating 1,000,000-bit stream from cipher ...")
    bits = generate_stream(k_master, 1_000_000)
    print("Running 15 NIST tests ...")
    R = run_all_15(bits)
    npass = sum(1 for _, (p, ok) in R.items() if ok)
    with open(out, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["test", "p_value", "pass"])
        for name, (p, ok) in R.items():
            w.writerow([name, "" if p is None else f"{p:.6f}", "PASS" if ok else "FAIL"])
    for name, (p, ok) in R.items():
        ps = "  ---  " if p is None else f"{p:.4f}"
        print(f"  {name:24s} p={ps}  {'PASS' if ok else 'FAIL'}")
    print(f"TOTAL: {npass}/{len(R)} subtests pass")


if __name__ == "__main__":
    main()
