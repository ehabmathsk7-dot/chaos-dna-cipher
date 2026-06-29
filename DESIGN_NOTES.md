# Design Notes (auto-generated from architecture workflow)

## Integer-Path Contract (lossless guarantee)

INTEGER PATH CONTRACT (guarantees bit-exact lossless round-trip).

DTYPES: every value that influences a ciphertext byte is a Python int or numpy uint8/int64. The image, S(k), C(k), DNA bases, ENC/DEC tables, kd(k), rule(k) are ALL integer. Assert image.dtype==uint8 at entry and ciphertext.dtype==uint8 at exit (tests/test_integer_path_dtypes enforces).

WHERE FLOATS ARE ALLOWED (and ONLY here): inside chaos_maps.py the three maps iterate in float64 (x_L, x_T, Henon x/y). Floats are converted to integers EXACTLY ONCE, deterministically, at the extraction boundary:
  - rho_byte = int(math.floor(rho * 256)) & 0xFF          (rho = improved_logistic state in [0,1))
  - t_int    = int(math.floor(t * 1e8))                    (t = tent state in [0,1)); rule mixing uses (t_int + S(k)) % 8 + 1
  - henon ordering uses argsort (a comparison, not a float-to-byte cast) so float precision only affects ORDER, and the SAME order is reproduced identically on decrypt because the same seeds feed the same float sequence.
After these floor() casts, NO float ever re-enters the byte path. dna_add/sub/xor/complement, encode, decode operate purely on ints 0..3 with &3 masking; encode/decode use shifts/masks on uint8.

WHERE FLOATS ARE FORBIDDEN: dna.py (no float at all), the S(k) recurrence, kd(k) generation (g_dna mixes int(math.floor(x_L*2**32)) with S(k) by integer ops only), the C(k) computation, and reshape/permutation. No division producing float, no rounding other than the documented floor() at the extraction boundary, no np.float anywhere downstream of extraction.

DETERMINISM ACROSS ENCRYPT/DECRYPT (the crux):
1. Seeds are derived identically: decrypt receives h_P as the stored auth tag, so derive_seeds(h_P, K_master) reproduces x0_L,x0_H,y0_H,x0_T,mu,tent_r bit-identically.
2. Each chaotic map is advanced the SAME number of steps in the same order (transient discard count is a FIXED constant, e.g. 1000, hard-coded and identical both directions). Same float64 IEEE-754 arithmetic on the same platform yields identical sequences; floor() of identical floats yields identical bytes.
3. The feedback state S(k) is computed from RECOVERED ciphertext on decrypt: during decryption C(k-1) is already known (it is the input ciphertext), so S(k)=(S(k-1) XOR C(k-1) XOR rho_byte) & 0xFF matches the encrypt-time value exactly. C(-1) and S(-1) are a fixed IV derived from key material (derive_iv), identical both directions.
4. rule(k) depends only on t_int and S(k) — both reproduced — so the same encoding rule is used to decode as was used to encode. A rule mismatch would silently corrupt, hence rule(k) is recomputed (never stored) and proven identical.

DNA ADD/SUB EXACT INVERSE: bases are ints in {0,1,2,3}. add(m,k)=(m+k)&3, sub(c,k)=(c-k)&3. For all m,k: sub(add(m,k),k)=((m+k)-k)&3=m (verified exhaustively over 16 cases in design). XOR is self-inverse (x^y^y=x); complement is an involution (3-(3-x)=x). The diffusion uses ADD forward / SUB inverse with the SAME kd(k) key bases, and the SAME rule(k) for encode/decode, so:
  decode(sub(encode(C,rule), kd), rule) == decode(sub(add(encode(P,rule),kd), kd), rule) == decode(encode(P,rule), rule) == P, bit-exact for every pixel and every rule 1..8.

ENCODE/DECODE IDENTITY: encode(p,r) slices p MSB-pair-first into 4 two-bit fields, maps via ENC[r]; decode maps back via DEC[r]=inverse(ENC[r]) and reassembles with shifts. Because DEC[r] is the exact inverse permutation of ENC[r] and shifts/masks are exact integer ops, decode(encode(p,r),r)==p for all 256 p and all 8 r (verified). The MSB-first byte order is a fixed convention applied identically on both sides.

## NIST Integration

SUITE CHOICE: Use the pure-Python randomness_testsuite-master (stevenang). Justification: (1) zero compiler requirement — sp80022suite needs MSVC build tools and has no wheels, a reproducibility/portability cost for a research codebase on Windows+py3.14; (2) it returns the FULL NIST p-value vectors (Serial=2, Random Excursions=8, Variant=18 per-state) whereas the C wrapper collapses these to a single double (lossy); (3) verified END-TO-END on THIS exact machine (py3.14.3/numpy2.4.4/scipy1.17.1) running all 15 tests on 100k bits, Universal on 400k, and batch_test.py on 12 sequences. Randomness testing is a one-shot evaluation step where the C suite's speed advantage does not dominate. Keep sp80022suite as an OPTIONAL fast path only if a confirmed bottleneck appears.

VENDORING: Copy these 13 files from data/_extracted/randomness_testsuite-master/randomness_testsuite-master/ into code/python/thirdparty/nist/: FrequencyTest.py, RunTest.py, Matrix.py, BinaryMatrix.py (required by Matrix), Spectral.py, TemplateMatching.py, Universal.py, Complexity.py, Serial.py, ApproximateEntropy.py, CumulativeSum.py, RandomExcursions.py, Tools.py, plus batch_test.py. Do NOT copy GUI.py/Main.py (tkinter; Main.py sets numpy.seterr('raise')). They have NO package structure, so add the folder to sys.path: `import sys; sys.path.insert(0, os.path.join(os.path.dirname(__file__),'thirdparty','nist'))`.

GENERATING >=1,000,000 BITS: The stream MUST come from the cipher. Encrypt a large/concatenated plaintext (e.g. tile or concatenate ciphertexts of several standard images, or encrypt a zero-image of size >= 128KB) and concatenate ciphertext bytes until >= 125,000 bytes (=1,000,000 bits); for Universal you need >=387,840 bits (use 400k+; 1M satisfies it). Convert: `bits = ''.join(f'{b:08b}' for b in cipher_bytes)` (== Tools.bytes_to_binary). Validate `set(bits) <= {'0','1'}`. Also build the keystream-only stream (encrypt all-zero image so byte k = C(k) with P=0) to test the diffusion PRNG directly — but NOTE per C2 this is still ciphertext-feedback-driven, not an isolated keystream.

CONSOLE FIX (was hit on cp1256): force UTF-8 before any NIST print: set env PYTHONUTF8=1 / PYTHONIOENCODING=utf-8, or `sys.stdout.reconfigure(encoding='utf-8')`, or run `python -X utf8`. Our nist_runner avoids printing non-ASCII.

COPY-PASTE CALL RECIPE (bits is a '0'/'1' str):
  FrequencyTest.monobit_test(bits)                      # 1
  FrequencyTest.block_frequency(bits, 128)              # 2
  RunTest.run_test(bits)                                # 3
  RunTest.longest_one_block_test(bits)                  # 4  (>=128 bits)
  Matrix.binary_matrix_rank_text(bits)                  # 5  (>=1024 bits)
  SpectralTest.spectral_test(bits)                      # 6  (>=1000 bits)
  TemplateMatching.non_overlapping_test(bits, template_pattern='000000001', block=8)  # 7
  TemplateMatching.overlapping_patterns(bits, pattern_size=9, block_size=1032)         # 8  (>=1032)
  Universal.statistical_test(bits)                      # 9  (>=387840 bits else (-1.0,False) skip)
  ComplexityTest.linear_complexity_test(bits, 500)      # 10 (>=1000 bits)
  Serial.serial_test(bits, 16)                          # 11 -> ((p1,b1),(p2,b2)) TWO p-values
  ApproximateEntropy.approximate_entropy_test(bits, 10) # 12
  CumulativeSums.cumulative_sums_test(bits, 0)          # 13 forward (mode is 2nd POSITIONAL)
  CumulativeSums.cumulative_sums_test(bits, 1)          # 14 backward
  RandomExcursions.random_excursions_test(bits)         # 15a -> list of 8 (state,state_int,xObs,p,pass); p at index [3]
  RandomExcursions.variant_test(bits)                   # 15b -> list up to 18 (state,val,count,p,pass); p at index [3]

ROBUST P EXTRACTION (== batch_test._extract): if len(result)>=3 -> error/short -> None; else p=float(result[0]); return None if p<0 else p (Universal returns -1.0 when skipped). For Serial extract both result[0][0] and result[1][0]; for excursions iterate r[3] per state. Coerce numpy scalars: float(p), bool(passed).

PASS RULE: per-test pass = p>=0.01 (alpha=0.01). To claim 'all 15 pass' for the paper, use batch aggregation (NIST Section 4) over m>=55 sequences of 1M bits each: import _run_all/_proportion_analysis/_uniformity_analysis from batch_test. Per test report PROPORTION passing in CI [0.99 ± 3*sqrt(0.01*0.99/m)] and UNIFORMITY p_T=gammaincc(9/2,chi2/2)>=0.0001. Generate the m sequences by encrypting m distinct plaintexts (or m key/IV variations) and write one '0'/'1' line each to a sequences file; `python batch_test.py sequences.txt` or call _run_all per line.

## Test Plan

1. GATE 0 (MUST PASS FIRST) Lossless round-trip: for every image in data/standard (lena/peppers 256&512) and data/special (allzero, all255) and 20 random uint8 arrays of assorted shapes, assert decrypt(encrypt(P,K),K,tag)==P bit-exact (np.array_equal). Any failure halts the pipeline — nothing else is meaningful until this is 100%.
2. CHECK 1 DNA correctness: assert ENC/DEC tables equal the paper Table 1; decode(encode(p,r),r)==p for all p in 0..255, all r in 1..8; dna_xor self-inverse; dna_add then dna_sub identity over all 16 base pairs; dna_complement involution. (All verified in design — re-assert in code.)
3. CHECK 2 Permutation inverse: invert_perm(apply_perm(flat,perm),perm)==flat for random flats and all dataset shapes.
4. CHECK 3 Determinism / seed reproduction: derive_seeds(h_P,K) produces identical seeds across calls; encrypt is deterministic for fixed (P,K); decrypt reconstructs the exact same chaotic byte stream (assert internal S(k), rule(k) sequences match between an instrumented encrypt and decrypt).
5. CHECK 4 Integer-path dtype audit: instrument diffusion/dna to assert every byte-path array dtype is uint8/int and no np.floating reaches dna/S(k)/C(k); the only float->int casts are the documented floor() at extraction.
6. CHECK 5 Plaintext sensitivity (C1, avalanche): flip ONE bit of ONE pixel of P; NPCR between the two ciphertexts ~99.6094% and UACI ~33.4635% to 4 decimals; report. Cross-validate NPCR/UACI against vendored thirdparty/chaos_metrics on the same pair.
7. CHECK 6 Key sensitivity: encrypt same P under K and K' (1-bit different); diff% = 100 - compare ~99.6%; also key_sensitivity over two perturbed keys.
8. CHECK 7 Statistical metrics: Shannon entropy of cipher ~8.0 (>7.997 target); adjacent-pixel correlation h/v/d near 0 for cipher (|r|<0.01) vs ~0.9+ for plaintext; GLCM contrast high; histogram flat — write results/processed/metrics.csv and figures/*.png.
9. CHECK 8 NIST SP 800-22 single sequence: run all 15 on a 1,000,000-bit cipher stream; every test p>=0.01 (Serial both p; excursions all states). Confirm Universal returns a real p (>=387840 bits).
10. CHECK 9 NIST batch aggregation: generate m>=55 sequences of 1M bits (distinct plaintexts/keys), run batch_test; for all 15 tests PROPORTION in NIST CI and UNIFORMITY p_T>=0.0001 — claim 'all 15 pass'.
11. CHECK 10 Executed CPA attack MUST FAIL: run cpa_attack; attacker assuming P=0 isolates keystream then applies to P!=0 — assert recovery accuracy ~1/256 (chance); assert XOR of two same-key different-plaintext ciphertexts is NOT key-only (NPCR ~99.6% between them); write verdict 'ATTACK FAILED' to results/processed/cpa_attack.csv.
12. CHECK 11 Performance/timing: time.perf_counter() encrypt+decrypt averaged over N runs per image size; record to CSV (informational, non-gating).

## Risks & Mitigations

- Float non-determinism between encrypt/decrypt would break round-trip. PREVENTED: floats touch the byte path only via a single documented floor() per state; transient-discard counts and step counts are fixed constants identical both directions; seeds are reproduced bit-identically via stored h_P tag + HMAC(K_master,h_P). Same-platform IEEE-754 guarantees identical sequences. GATE 0 catches any regression immediately.
- Rule(k) mismatch silently corrupts pixels (each step individually lossless). PREVENTED: rule(k) is recomputed from reproduced t_int and S(k), never stored; CHECK 3 asserts encrypt/decrypt rule sequences match.
- Using DNA add without an exact inverse, or making add/sub depend on the encoding rule, breaks losslessness. PREVENTED: add/sub live in the FIXED A=0,T=1,C=2,G=3 Z4 algebra (rule-independent per the paper's implementation_notes); sub is the exact inverse of add (verified exhaustively); rule only controls encode/decode mapping.
- Feedback IV (C(-1),S(-1)) divergence. PREVENTED: derive_iv computes the IV deterministically from key material, identical both directions; documented as part of the contract.
- CPA weakness if P=0 isolates a reusable keystream (the classic chosen-plaintext break of feed-forward-only ciphers). PREVENTED BY DESIGN (C2): S(k) depends on C(0..k-1), so the diffusion factor at k is a function of prior CIPHERTEXT; encrypting P=0 still produces ciphertext-dependent state, so the recovered 'stream' does not apply to any other plaintext. cpa_attack.py executes and proves accuracy ~1/256.
- Numpy uint8 wraparound vs intended mod-256 (e.g. one-pixel test) — wrap differs from MATLAB saturate. PREVENTED: use explicit %256 / int math for the one-pixel change; S(k) uses &0xFF deliberately (mod-256 is the intended algebra).
- NIST console UnicodeEncodeError on cp1256 (hit during examination). PREVENTED: nist_runner forces UTF-8 stdout / sets PYTHONUTF8, avoids printing non-ASCII.
- NIST Universal silently skipped (<387840 bits) giving a false 'fail'. PREVENTED: generate >=1,000,000 bits; extract_p returns None for the -1.0 skip rather than counting it as fail; runner asserts a real Universal p before claiming completeness.
- Importing wrong/buggy reference helpers (npcr.npcr_ instead of npcr.npcr; uaci color channel-0; contrast_analysis rgb2gray*255 overflow). PREVENTED: vendor only npcr.npcr/uaci.uaci/shanon_entro.shannon_entropy as cross-check; primary metrics are our vectorized reimplementations; GLCM reimplemented on array without rgb2gray*255 and without /255.
- Non-square or non-8-divisible images breaking permutation/blocking. PREVENTED: permutation works on flat M*N (no 8x8 blocking requirement in our scheme); validate shapes; argsort handles any length.
- Reading plaintext bytes inconsistently (shape/order) changes h_P. PREVENTED: sha512_image hashes P.tobytes() in fixed C-order plus a shape header; identical at encrypt and the receiver-side tag.
- Performance: pure-Python sequential diffusion over M*N pixels and slow NIST tests (Serial m=16, ApproxEntropy, LinearComplexity) on 1M bits. MITIGATED: vectorize all non-feedback stages; keep diffusion loop tight (precompute kd/rho/t arrays where order allows but S(k)/C(k) stay sequential); budget seconds-per-test for NIST; metrics vectorized.

## Module Architecture

### code/python/chaos_maps.py
- responsibility: Three chaotic maps as pure deterministic float generators with mandatory transient discard (500-1000 iters). Produces float state streams ONLY; never touches a ciphertext byte directly except via documented floor() extraction. Improved Logistic, Henon (2D), Tent. Fixed params a=1.4,b=0.3 for Henon; mu in (0,4] and tent r passed in from key schedule.
- public: improved_logistic_step(x: float, mu: float) -> float  # x' = (mu*x*(1-x) + (4-mu)/4*sin(pi*x)) % 1.0, tent_step(x: float, r: float) -> float  # x<0.5: r*x else r*(1-x), henon_step(x: float, y: float, a: float=1.4, b: float=0.3) -> tuple[float,float], logistic_stream(x0: float, mu: float, n: int, transient: int=1000) -> np.ndarray[float64], henon_argsort_perm(x0: float, y0: float, n: int, transient: int=1000) -> np.ndarray[int64]  # argsort of Henon x-sequence -> permutation of length n, tent_stream(x0: float, r: float, n: int, transient: int=1000) -> np.ndarray[float64]
- depends_on: numpy
- reuse: write-from-scratch. REFERENCE-ONLY the logistic primitive shape from Image-encryption-using-chaos-theory Chaos/Xn.py (r=3.9999) and the Lorenz/Henon transient-discard pattern (16000 warmup) from image-encryption-scheme-master src/lorentz.m & random_row.m. Our maps differ (improved logistic + sin term).

### code/python/dna.py
- responsibility: Pure-integer DNA layer. Bases are ints 0..3 (A=0,T=1,C=2,G=3 FIXED for algebra). 8 encoding rules from paper Table 1 as ENC/DEC lookup tables. encode/decode of a uint8 pixel into/out of 4 bases (MSB-pair-first). XOR(Table 2), ADD(Z4 Cayley), SUB(inverse), COMPLEMENT. Vectorized over numpy arrays. No floats anywhere.
- public: build_enc_dec() -> tuple[np.ndarray, np.ndarray]  # ENC[8+1][4], DEC[8+1][4]; index by rule 1..8, encode_pixels(p: np.ndarray[uint8], rule: np.ndarray[uint8]) -> np.ndarray[uint8]  # shape (N,4) bases; per-element rule, decode_pixels(bases: np.ndarray[uint8], rule: np.ndarray[uint8]) -> np.ndarray[uint8]  # (N,4)->(N,) uint8, dna_xor(a: np.ndarray, b: np.ndarray) -> np.ndarray  # a^b on bases (self-inverse), dna_add(a: np.ndarray, b: np.ndarray) -> np.ndarray  # (a+b)&3, dna_sub(a: np.ndarray, b: np.ndarray) -> np.ndarray  # (a-b)&3 ; inverse of dna_add, dna_complement(a: np.ndarray) -> np.ndarray  # 3-a
- depends_on: numpy
- reuse: write-from-scratch. Tables borrowed directly from the DNA paper examination (s44147-023-00228-2 Table 1 encode, Table 2 XOR; add/sub from standard Z4 convention in implementation_notes). Losslessness verified in design.

### code/python/key_schedule.py
- responsibility: Key derivation. h_P = SHA-512(plaintext bytes). Mix h_P with secret K_master via HMAC-SHA512(key=K_master, msg=h_P) then expand with a SHA-512 based counter KDF into the four seeds (x0_L, x0_H, y0_H, x0_T) in (0,1), plus mu and tent r in valid ranges, all derived from disjoint 64-bit big-endian integer slices scaled to (0,1). Deterministic and reproducible. Receiver stores h_P as auth tag for decryption.
- public: sha512_image(P: np.ndarray[uint8]) -> bytes  # 64 bytes over P.tobytes() in C-order with shape header, derive_seeds(h_P: bytes, k_master: bytes) -> dict  # {'x0_L','x0_H','y0_H','x0_T','mu','tent_r'} all float in valid ranges + 'mix' raw bytes, kdf_expand(seed_material: bytes, nbytes: int) -> bytes  # SHA-512 counter-mode KDF, seeds_from_key(P: np.ndarray, k_master: bytes) -> tuple[dict, bytes]  # returns (seeds, h_P)
- depends_on: hashlib, hmac, numpy
- reuse: write-from-scratch. REFERENCE-ONLY the deterministic-seed-from-key idea from Image-encryption-using-chaos-theory Chaos/Key.py/XInitial.py/YInitial.py (bit-slice to (0,1)); we replace its ad-hoc bit ordering with SHA-512/HMAC big-endian slices.

### code/python/permutation.py
- responsibility: Confusion stage. Build Perm = argsort(Henon x-sequence of length M*N) and apply/invert it on the flattened image. P'(k)=P(Perm(k)). Provides exact inverse permutation for decryption.
- public: build_permutation(x0_H: float, y0_H: float, m: int, n: int) -> np.ndarray[int64], apply_perm(flat: np.ndarray[uint8], perm: np.ndarray[int64]) -> np.ndarray[uint8], invert_perm(flat: np.ndarray[uint8], perm: np.ndarray[int64]) -> np.ndarray[uint8]  # uses argsort(perm) or scatter
- depends_on: numpy, chaos_maps
- reuse: write-from-scratch. REFERENCE-ONLY random_row.m (Henon permutation) from image-encryption-scheme-master.

### code/python/diffusion.py
- responsibility: THE ORIGINALITY: deep ciphertext-feedback diffusion, strictly sequential per pixel k. Maintains float states x_L,x_T advanced by improved-logistic/tent; integer feedback state S(k)=(S(k-1) XOR C(k-1) XOR floor(rho*256)) &255. rule(k)=((floor(t*1e8)+S(k))%8)+1. kd(k)=G_DNA(x_L,S(k)) -> 4 key bases. C(k)=dna_decode(dna_add(dna_encode(P'(k),rule(k)), kd(k)), rule(k)). Inverse reverses ADD->SUB and recomputes S(k) from already-recovered C(k-1). Pure integer on the byte path; floats only feed floor() to make rho/t bytes.
- public: g_dna(x_L: float, s_k: int) -> np.ndarray[uint8]  # 4 key bases, deterministic integer mix of floor(x_L*2^32) and S(k), diffuse(p_perm: np.ndarray[uint8], seeds: dict, enc: np.ndarray, dec: np.ndarray, c0_iv: int) -> np.ndarray[uint8]  # forward; returns ciphertext flat, undiffuse(c: np.ndarray[uint8], seeds: dict, enc: np.ndarray, dec: np.ndarray, c0_iv: int) -> np.ndarray[uint8]  # inverse
- depends_on: numpy, chaos_maps, dna
- reuse: write-from-scratch (this is the novel contribution). REFERENCE-ONLY the reversible per-pixel op-selection + reverse-order-on-decrypt pattern from Image-encryption-using-chaos-theory Chaos/Encryption.py/Check.py.

### code/python/cipher.py
- responsibility: Top-level cipher orchestration tying schedule->permutation->diffusion. encrypt(P,K)->(C,tag); decrypt(C,K,tag)->P. Handles 2D<->flat reshape, fixed C(-1) IV derived from key, and stores h_P tag.
- public: encrypt(P: np.ndarray[uint8], k_master: bytes) -> tuple[np.ndarray[uint8], bytes]  # returns (cipher_2d, h_P_tag), decrypt(C: np.ndarray[uint8], k_master: bytes, h_P_tag: bytes) -> np.ndarray[uint8], derive_iv(seeds: dict) -> int  # C(-1) and S(-1) initial bytes from key material
- depends_on: numpy, key_schedule, permutation, diffusion, dna
- reuse: write-from-scratch.

### code/python/metrics.py
- responsibility: Vectorized numpy security metrics: NPCR, UACI, Shannon entropy, GLCM contrast, adjacent-pixel correlation (h/v/d), MSE/PSNR. Cross-validated against the vendored reference helpers.
- public: npcr(c1: np.ndarray, c2: np.ndarray) -> float, uaci(c1: np.ndarray, c2: np.ndarray) -> float, shannon_entropy(img: np.ndarray) -> float, glcm_contrast(gray_uint8: np.ndarray) -> float, correlation(img: np.ndarray, t: int=3000, direction: str='h', rng=None) -> float, mse(a,b)->float, psnr(a,b)->float, key_sensitivity(mid, *others) -> float
- depends_on: numpy, scikit-image (graycomatrix/graycoprops), scipy.stats (optional)
- reuse: reuse/adapt. Reimplement formulas vectorized; cross-check against vendored thirdparty/chaos_metrics (npcr.npcr, uaci.uaci, shanon_entro.shannon_entropy) borrowed-directly from Image-encryption-in-chaos.-master. GLCM params (d=1, 4 angles, levels=256, symmetric, normed) referenced from contrast_analysis.py but reimplemented on array (no rgb2gray*255, no /255).

### code/python/thirdparty/chaos_metrics/__init__.py + npcr.py + uaci.py + shanon_entro.py
- responsibility: Vendored reference metric functions for cross-validation ONLY. Copied verbatim (function bodies) from Image-encryption-in-chaos.-master with cv2/tabulate/__main__ stripped.
- public: npcr.npcr(c1_PIL, c2_PIL) -> float, uaci.uaci(im1_PIL, im2_PIL) -> float, shanon_entro.shannon_entropy(im) -> float
- depends_on: PIL, numpy, scipy.stats
- reuse: borrow-directly from Image-encryption-in-chaos.-master (npcr.npcr line 30 NOT npcr_; uaci.uaci; shanon_entro.shannon_entropy). Wrap arrays via Image.fromarray(arr.astype('uint8')).

### code/python/thirdparty/nist/  (vendored randomness_testsuite .py modules)
- responsibility: The 12 pure-Python NIST SP 800-22 modules + batch_test.py copied into the project so sys.path import works without the Arabic external path. FrequencyTest, RunTest, Matrix, BinaryMatrix, Spectral, TemplateMatching, Universal, Complexity, Serial, ApproximateEntropy, CumulativeSum, RandomExcursions, Tools, batch_test.
- public: (all @staticmethod) FrequencyTest.monobit_test, block_frequency; RunTest.run_test, longest_one_block_test; Matrix.binary_matrix_rank_text; SpectralTest.spectral_test; TemplateMatching.non_overlapping_test, overlapping_patterns; Universal.statistical_test; ComplexityTest.linear_complexity_test; Serial.serial_test; ApproximateEntropy.approximate_entropy_test; CumulativeSums.cumulative_sums_test; RandomExcursions.random_excursions_test, variant_test; batch_test._run_all/_proportion_analysis/_uniformity_analysis/_extract; Tools.bytes_to_binary
- depends_on: numpy, scipy
- reuse: borrow-directly from randomness_testsuite-master (verified working on this machine: py3.14.3/numpy2.4.4/scipy1.17.1). Do NOT vendor GUI.py/Main.py (tkinter).

### code/python/nist_runner.py
- responsibility: Generate a >=1,000,000-bit stream from cipher output and run all 15 tests + NIST Section 4 batch aggregation. Forces UTF-8 stdout to avoid the cp1256 console crash. Robust p-value extraction. Writes results CSV.
- public: bits_from_cipher(cipher_bytes: bytes) -> str  # ''.join(f'{b:08b}' for b in bytes), generate_stream(k_master: bytes, nbits: int=1_000_000) -> str  # encrypt many plaintexts / keystream concat, run_all_15(bits: str) -> dict  # name->p (None on skip/error) via extract_p helper, run_batch(sequences: list[str]) -> dict  # proportion + uniformity per test, main() -> None  # writes results/processed/nist.csv
- depends_on: thirdparty/nist, cipher, numpy
- reuse: borrow-directly the call recipe and _extract/batch helpers from randomness_testsuite-master integration recipe.

### code/python/cpa_attack.py
- responsibility: A REAL executed chosen-plaintext attack that MUST FAIL, demonstrating condition C2. Attacker fixes K, chooses plaintexts (all-zero, all-255, single-pixel-flips, structured) and attempts to isolate/predict the keystream by assuming P=0 reveals it. Shows that because S(k) depends on C(0..k-1), the all-zero plaintext does NOT isolate a reusable keystream: encrypting two different plaintexts under same key yields ciphertexts whose XOR is NOT a key-only function. Quantifies attack failure (recovery accuracy ~ chance).
- public: attempt_keystream_isolation(k_master: bytes, shape) -> dict  # encrypt P=0, derive candidate stream, test on P!=0, predict_next_byte_attack(k_master: bytes, shape, trials: int) -> float  # attacker prediction success rate; expect ~1/256, run_cpa(k_master: bytes) -> dict  # full report: success_rate, npcr between same-key different-plaintext ciphers, verdict, main()->None  # writes results/processed/cpa_attack.csv and asserts attack fails
- depends_on: cipher, metrics, numpy
- reuse: write-from-scratch.

### code/python/tests/test_cipher.py
- responsibility: pytest suite. GATE TEST FIRST: lossless 100% round-trip on standard + special images and random arrays. Then DNA table laws, add/sub inverse, encode/decode identity all 8 rules, permutation inverse, determinism across encrypt/decrypt, plaintext sensitivity (NPCR/UACI bounds), key sensitivity, integer-path assertion (no float dtype in byte path).
- public: test_roundtrip_lossless(), test_dna_encode_decode_identity(), test_dna_add_sub_inverse(), test_dna_tables_match_paper(), test_permutation_inverse(), test_determinism(), test_plaintext_sensitivity(), test_key_sensitivity(), test_integer_path_dtypes()
- depends_on: pytest, numpy, cipher, dna, permutation, metrics
- reuse: write-from-scratch.

### code/python/run_all.py
- responsibility: End-to-end runner. Loads data/standard + data/special, encrypts/decrypts, asserts round-trip, computes all metrics -> results/processed/metrics.csv, renders histograms/correlation-scatter/keyspace figures -> figures/*.png (matplotlib Agg), runs nist_runner and cpa_attack. Single entry point reproducing all paper artifacts.
- public: main() -> None, encrypt_dataset(paths, k_master) -> dict, write_metrics_csv(rows, path), render_figures(...)
- depends_on: cipher, metrics, nist_runner, cpa_attack, matplotlib, PIL
- reuse: write-from-scratch. Plot recipes (hist on real channels 256 bins; scatter s=2,k/r markers, labels 'Pixel value on location(x,y)') borrowed from Image-encryption-using-chaos-theory histogram.py/coplot.py but fixed (real channels, random full-image sampling).
