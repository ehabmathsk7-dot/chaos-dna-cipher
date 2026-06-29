# Chaos–DNA Image Cipher with Deep Ciphertext-Feedback Key Coupling

Reference Python implementation for the paper:

> **A chosen-plaintext-resistant chaos–DNA image cipher with deep ciphertext-feedback key coupling**
> Ehab Shaker Ali, Hossein Kheiri — Department of Applied Mathematics, Faculty of
> Mathematics, Statistics and Computer Science, University of Tabriz, Tabriz, Iran.

The cipher binds the key to the plaintext (SHA-512 + HMAC + counter-mode KDF) and
adds a **deep ciphertext-feedback diffusion** stage whose per-pixel transformation
depends on the *entire accumulated ciphertext*, so no fixed equivalent key exists.
An integer-only critical path guarantees bit-exact lossless decryption.

## Repository layout
```
chaos_maps.py      improved logistic, Hénon, tent maps (transient discard)
dna.py             integer DNA layer (8 rules, add/sub/xor/complement)
key_schedule.py    SHA-512(P) mixed with master key via HMAC -> seeds (KDF)
permutation.py     Hénon-argsort permutation + inverse
diffusion.py       deep ciphertext-feedback diffusion (the novelty)
cipher.py          encrypt / decrypt orchestration
metrics.py         NPCR, UACI, entropy, correlation, GLCM, PSNR, SSIM
nist_runner.py     drive the NIST SP 800-22 suite + batch aggregation
cpa_attack.py      executed chosen-plaintext attack (must FAIL)
robustness.py      noise / cropping robustness evaluation
make_figures.py    figure generation
run_all.py         end-to-end: encrypt dataset, metrics, NIST, CPA, figures
prepare_data.py    fetch / generate the standard test images
tests/             pytest (lossless round-trip gate + unit tests)
thirdparty/        vendored helpers (see Attribution below)
results/           generated result files (CSV) reported in the paper
```

## Requirements
Python 3.11+ with the packages in `requirements.txt`:
```
pip install -r requirements.txt
```
(numpy, scipy, scikit-image, Pillow, matplotlib.)

## Usage
```
python prepare_data.py        # obtain the standard test images
python run_all.py             # full pipeline -> results/ and figures
python -m pytest tests/       # verify lossless round-trip + unit tests
```

## Reproducing the paper's numbers
`run_all.py` regenerates the CSV files in `results/` (entropy, correlation,
NPCR/UACI, NIST batch, CPA outcome, key sensitivity, robustness, timing), which are
the exact values reported in the paper.

## Attribution
`thirdparty/nist/` vendors the NIST SP 800-22 randomness test suite and
`thirdparty/chaos_metrics/` vendors NPCR/UACI/entropy helpers, used only for
cross-checking. They remain under their respective original licenses; all other code
in this repository is released under the MIT License (see `LICENSE`).

## Citation
If you use this code, please cite the paper above (Turkish Journal of Electrical
Engineering & Computer Sciences, forthcoming).
