# Repository Examination (what to reuse vs write)

## Image-encryption-in-chaos.-master (local extract at C:/Users/asus/Desktop/البحوث الخاصة بي/plaintext-related key/data/_extracted/Image-encryption-in-chaos.-master/Image-encryption-in-chaos.-master)  [Python]
purpose: A chaos-based image encryption study project. It implements four chaotic encryption maps (LOGISTIC, PWLCM, 2D-LSCM/DLSCM2, LSCML) plus a suite of security-analysis helpers (NPCR, UACI, Shannon entropy, GLCM contrast, key-sensitivity match%, encryption/decryption timing). We want to REUSE the analysis helpers to cross-validate our own Chaos-DNA cipher and only REFERENCE the maps.

- **npcr.npcr** (npcr.py (lines 30-48)) -> borrow-directly
  - interface: npcr(c1, c2) -> float percent. Inputs: two PIL.Image objects (NOT paths, NOT numpy arrays). Uses c1.size -> (width,height) and c1.load() pixel access pixel[i,j]. Auto-detects RGB vs grayscale via try/except: if pixels are tuples it iterates 3 channels, else treats as scalar. Output: NPCR as a percentage (0-100).
  - logic: RGB branch: s = count of (i,j,k) with pixel1[i,j][k] != pixel2[i,j][k] over k in {0,1,2}; per = s/(W*H*3)*100. Grayscale branch (TypeError fallback): s = count of (i,j) with pixel1[i,j] != pixel2[i,j]; per = s/(W*H)*100. This is the standard NPCR = (1/T)*sum(D(i,j))*100 where D=1 if pixels differ else 0, but counted per-channel for color and averaged into one number over all channels.
  - notes: Use npcr.npcr, NOT npcr.npcr_ (lines 22-28) which is buggy: its sumofpixel/rateofchange take an index arg i that is unused, so it averages the SAME grayscale-only value 3 times, and rateofchange indexes pixel[x,y] as a scalar so it raises on RGB tuple pixels. For our Chaos-DNA cipher (grayscale uint8) the grayscale branch is what runs. Pure-Python double loop -> O(W*H), slow on large images but fine for validation. Convert numpy arrays to PIL via Image.fromarray(arr.astype(uint8)) before calling.
- **uaci.uaci** (uaci.py (lines 4-18)) -> borrow-directly
  - interface: uaci(image1, image2) -> float percent. Inputs: two PIL.Image objects. Uses image1.size -> (width,height) and .load(). Output: UACI as percentage (0-100).
  - logic: value = sum over all pixels of |p1 - p2|/255, then value = (value/(W*H))*100. RGB branch uses ONLY channel 0: |pixel1[x,y][0]-pixel2[x,y][0]|. Grayscale branch (TypeError): |pixel1[x,y]-pixel2[x,y]|. Standard UACI = (1/T)*sum(|c1-c2|/255)*100.
  - notes: GOTCHA for color: it only averages channel 0, NOT the mean of R,G,B. For our grayscale uint8 cipher this is exactly the textbook UACI, so it is safe to borrow directly. The uaci.py file also has rootmeansquareerror() (lines 20-39) which is buggy for grayscale (value2/value3 stay 0 but it still divides the sum by 3) - reimplement RMSE yourself if needed, do not borrow it.
- **shanon_entro.shannon_entropy** (shanon_entro.py (lines 5-9)) -> borrow-directly
  - interface: shannon_entropy(im) -> float bits. Input: a PIL.Image (or any object accepted by np.array, including a numpy uint8 array). Output: Shannon entropy in bits (ideal ~8.0 for an 8-bit cipher image).
  - logic: image=np.array(im); hist=np.histogram(image, bins=range(257))[0]  (256 bins, 0..255); hist=hist/sum(hist) (probabilities); return scipy.stats.entropy(hist, base=2) = -sum(p_i * log2(p_i)) over nonzero bins. Standard global Shannon entropy H(m) = -sum p(m_i) log2 p(m_i).
  - notes: Works directly on grayscale uint8 numpy arrays (np.histogram flattens). For a color image np.histogram flattens all channels into one 256-bin histogram (joint, not per-channel) - fine for grayscale. scipy.stats.entropy handles zero-probability bins safely. Trivially small; could also reimplement in one line, but borrowing is fine.
- **contrast_analysis.contrast_analysis** (contrast_analysis.py (lines 5-25)) -> reference-only
  - interface: contrast_analysis(fname) -> float. Input: a FILE PATH string (NOT an array, NOT a PIL image) - it calls skimage.io.imread(fname). Output: average GLCM contrast divided by 255.
  - logic: Load image; if RGB, image_gray=color.rgb2gray(image) (float 0..1) else use as-is; image_gray_uint=(image_gray*255).astype(uint8). GLCM via graycomatrix(distances=[1], angles=[0,pi/4,pi/2,3pi/4], levels=256, symmetric=True, normed=True). contrast at each angle via graycoprops(glcm,'contrast'); average_contrast=mean of the four; return average_contrast/255. GLCM contrast = sum_{i,j} (i-j)^2 * P(i,j).
  - notes: Two issues for direct reuse: (1) takes a PATH not an array, so you must write the image to disk first or refactor; (2) the rgb2gray try/except: if image is ALREADY grayscale uint8 (our case after imread), rgb2gray raises, the except keeps it as-is, then it multiplies an already-0..255 uint8 by 255 -> overflow/wraparound, corrupting the contrast. (3) final /255 normalization is non-standard. RECOMMEND: reimplement using graycomatrix/graycoprops directly on your numpy uint8 array (skip the rgb2gray*255 step and the /255). Use this file only as a reference for the GLCM parameter choices (d=1, 4 angles, levels=256, symmetric, normed).
- **key_sensitivity_analysis.compare** (key_sensitivity_analysis.py (lines 11-22)) -> borrow-directly
  - interface: compare(img1, img2) -> float percent (or -1 on mismatch). Inputs: two PIL.Image objects. Requires img1.size==img2.size and img1.mode==img2.mode (else returns -1). Uses img.getpixel((i,j)). Output: percentage of MATCHING pixels (0-100).
  - logic: match_count = number of (i,j) where img1.getpixel((i,j))==img2.getpixel((i,j)); percent_match=(match_count/(W*H))*100. For key sensitivity you typically want the DIFFERENCE: 100 - percent_match (NPCR-like). A good cipher with a 1-bit key change should give percent_match near 100/256 ~ 0.39% for grayscale, i.e. ~99.6% differing.
  - notes: compare() is generic and reusable for our key-sensitivity test (encrypt same plaintext under two near-identical keys, then call compare on the two ciphertexts). The ksa_* driver functions (ksa_pwlcm/ksa_logistic/ksa_2dlscm/ksa_lscml) are hard-wired to this repo's maps - reference-only, write your own driver calling compare(). Note ksa_lscml has a copy-paste bug: match2=compare(img1,img2) instead of comparing the decrypted pair.
- **timer.time_* pattern** (timer.py (lines 11-57)) -> reference-only
  - interface: time_<map>(fname) -> float seconds. Pattern: img=open(fname); start=time(); c=encrypt(...); end=time(); t0=end-start; same for decrypt -> t1; return t0+t1. Output: total encrypt+decrypt wall-clock seconds.
  - logic: t_total = (t_enc) + (t_dec) using time.time() wall clock. No averaging/repeats.
  - notes: Trivial wall-clock timing tied to this repo's encrypt/decrypt signatures. Reimplement for our cipher; prefer time.perf_counter() over time.time() and average over multiple runs for stable numbers. Use only as a structural reference.
- **npcr.rateofchange / npcr.sumofpixel / npcr.npcr_** (npcr.py (lines 4-28)) -> reimplement
  - interface: Internal helpers for the alternate npcr_(c1,c2).
  - logic: rateofchange builds a 0/1 difference matrix; sumofpixel sums it; npcr_ averages three calls. Intended NPCR-by-averaging-3-channels.
  - notes: Do NOT reuse. Buggy: the per-channel index i is ignored, pixel[x,y] is indexed as a scalar (breaks on RGB), and it averages the identical value three times. Listed only so you avoid accidentally importing npcr_ instead of npcr.

integration: For our Chaos-DNA cipher (grayscale uint8, working in numpy arrays) on Windows + Python 3.14.3:

1. Dependencies are already installed in the active interpreter: Pillow 12.2.0, numpy 2.4.4, scipy 1.17.1, scikit-image 0.26.0. (cv2/tabulate/matplotlib are NOT needed for the metrics; only the repo's map __main__ drivers use them.)

2. Copy npcr.py, uaci.py, shanon_entro.py into a local vendored folder (e.g. our_project/thirdparty/chaos_metrics/) so we can import npcr.npcr, uaci.uaci, shanon_entro.shannon_entropy. Do NOT copy the maps or the __main__ blocks (they reference cv2 and a missing encrypt module).

3. Adapter: npcr.npcr, uaci.uaci, and compare() all expect PIL.Image objects, but our pipeline holds numpy uint8 arrays. Wrap them:
   from PIL import Image
   import npcr, uaci
   def to_pil(arr):  # arr: HxW uint8 grayscale
       return Image.fromarray(arr.astype('uint8'))
   npcr_val = npcr.npcr(to_pil(plain), to_pil(cipher))
   uaci_val = uaci.uaci(to_pil(plain), to_pil(cipher))
   For NPCR/UACI in the differential sense, plain/cipher should be two CIPHERTEXTS of plaintexts differing by one pixel (flip one bit of one pixel), per timer.flip_random_pixel pattern.

4. Entropy works on arrays directly: shanon_entro.shannon_entropy(cipher_uint8_array); target ~8.0.

5. Key sensitivity: from key_sensitivity_analysis import compare; encrypt the same plaintext under key K and key K' (1-bit different); diff_pct = 100 - compare(to_pil(cipher_K), to_pil(cipher_Kprime)); expect diff_pct ~99.6%.

6. Contrast (GLCM): do NOT call contrast_analysis(fname) on an already-grayscale array path (the rgb2gray*255 path overflows). Instead reimplement directly:
   from skimage.feature import graycomatrix, graycoprops
   import numpy as np
   def glcm_contrast(gray_uint8):
       glcm = graycomatrix(gray_uint8, distances=[1], angles=[0, np.pi/4, np.pi/2, 3*np.pi/4], levels=256, symmetric=True, normed=True)
       return float(np.mean(graycoprops(glcm, 'contrast')[0]))
   (Drop the /255; report raw GLCM contrast, which is the conventional metric.)

7. Timing: reimplement with time.perf_counter() around our own encrypt/decrypt, averaged over N runs.

8. Cross-validation sanity check: run these helpers on the repo's own images/ (plain) vs encrypted/logistic|pwlcm|lscml|2dlscm/ (cipher) folders to confirm the helpers reproduce the repo's reported numbers before trusting them on our cipher.
gotchas:
  - PIL .size returns (width, height); the helpers loop x in width and y in height and index pixel[x,y]. Our numpy arrays are (height, width); Image.fromarray handles the transpose correctly, but be consistent - always go through to_pil() rather than passing arrays.
  - NPCR: use npcr.npcr (line 30), NEVER npcr.npcr_ (line 22). npcr_ is broken for RGB and averages the same value 3x.
  - UACI for COLOR images only uses channel 0 (pixel[x,y][0]), so it is NOT the true 3-channel mean UACI. For grayscale (our case) it is exactly correct.
  - uaci.rootmeansquareerror is buggy for grayscale (divides a single-channel sum by 3). Do not reuse; reimplement RMSE if needed.
  - contrast_analysis(fname) takes a PATH, not an array, AND its rgb2gray/except path multiplies an already-uint8 grayscale image by 255 causing overflow. Reimplement GLCM contrast directly on the array (see recipe step 6); the /255 normalization is also non-standard.
  - All metric loops are pure-Python double/triple loops (O(W*H) or O(W*H*3)); they are very slow on 1024x1024 images. Acceptable for one-off validation but consider vectorized numpy equivalents (np.mean(a!=b)*100 for NPCR, np.mean(np.abs(a.astype(int)-b.astype(int))/255)*100 for UACI) for speed, then cross-check against these reference implementations.
  - shannon_entropy on a COLOR image builds one joint 256-bin histogram over all channels flattened, not per-channel - only meaningful for grayscale.
  - The __main__ blocks and the driver files (Diff.py, timer.py, key_sensitivity_analysis.py top-level, contrast_analysis.py __main__) import cv2/tabulate and the repo's own maps plus a missing 'encrypt' module - importing those modules at top level pulls in those deps. Vendor only the metric FUNCTIONS, or guard imports, to avoid pulling cv2/tabulate/matplotlib.
  - The maps themselves (LOGISTIC.py, PWLCM.py, DLSCM2.py, LSCML.py) are REFERENCE-ONLY per the task. Note LOGISTIC/PWLCM return PIL images and take/return via PIL; DLSCM2/LSCML take cv2 BGR numpy arrays and return float64 arrays (DLSCM2.encrypt returns just the array; LSCML.encrypt returns (array, scramble_key) and needs the key for decrypt). Their key derivation (sha256(key)[:12] -> q,u,w ratios) is a useful reference if we want a comparable keyspace argument.
  - No correlation-coefficient helper exists in this repo. The task's 'correlation/contrast' item maps ONLY to GLCM contrast (contrast_analysis.py). If we need adjacent-pixel correlation coefficients for cross-validation we must write that ourselves (it is not borrowable from here).

## Image-encryption-using-chaos-theory-latest-24-april (located at C:/Users/asus/Desktop/البحوث الخاصة بي/plaintext-related key/data/_extracted/Image-encryption-using-chaos-theory-latest-24-april/Image-encryption-using-chaos-theory-latest-24-april)  [Python]
purpose: A chaos-theory (dual logistic-map) RGB image encryption/decryption project plus a standalone Tkinter "Image Analyser Tool" that runs the standard image-cipher security analyses: correlation coefficient (+scatter plot), RGB histogram, NPCR, UACI, RMSE, and a logistic-map bifurcation diagram. We want to REUSE the analysis/plotting recipes and REFERENCE the encrypt/decrypt+key-derivation structure.

- **Correlation coefficient (Pearson, adjacent pixels, per-channel avg)** (correlationcofficient.py) -> reimplement
  - interface: corr_of_rgb(loc: str) -> float. Input: file path to an RGB image. Output: single float = average of R,G,B horizontal adjacent-pixel correlation. Internals use helpers co1/co2/co3/co4(color_index, height, width, pixels) that operate on PIL pixels[x,y][channel].
  - logic: Pearson correlation between adjacent horizontal pixel pairs (x,y) and (x+1,y). r = (N*Sum(x_i*y_i) - Sum(x_i)*Sum(y_i)) / sqrt( (N*Sum(x_i^2) - (Sum x_i)^2) * (N*Sum(y_i^2) - (Sum y_i)^2) ). Final = (r+g+b)/3. Here N=height*width.
  - notes: Borrow the FORMULA only. The implementation is buggy/fragile: uses module-level globals value_of_x/value_of_y that must be manually reset to 0 between channels (easy to get wrong), and the N normalization (value*height*width) is an odd scaling that only cancels out by luck. Reimplement cleanly with numpy: pair = img[:, :-1] and img[:, 1:] flattened, then np.corrcoef. Much faster and correct.
- **Correlation scatter plot (adjacent pixel distribution)** (coplot.py) -> borrow-directly
  - interface: coplot_horizontal(loc: str, output: str) -> None (saves output+'/coplot_horizontal.png'); coplot_vertical(loc: str) -> None (plt.show()). Builds two lists list_of_pixels_of_x (pixel[x,y][0]) and list_of_pixels_of_y (pixel[x+1,y][0]) over a 50x50 region.
  - logic: Scatter of red-channel value at (x,y) vs (x+1,y). matplotlib calls: plt.scatter(xs, ys, label='Pixel', color='k', s=2, edgecolors='r'); plt.xlabel('Pixel value on location(x,y)'); plt.ylabel('Pixel value on location(x+1,y)'); plt.title('correlation coefficient graph'); plt.legend(); plt.savefig(output+'/coplot_horizontal.png').
  - notes: This is the plotting recipe to adopt. Two real bugs to fix when adapting: (1) it only samples a hardcoded 50x50 corner, not the whole image / not a random sample; (2) it only uses channel [0] (red). For our use, sample N random pixels across the full image and ideally plot all 3 channels. Keep the marker style (s=2, k/r) and axis labels.
- **RGB histogram (matplotlib)** (histogram.py) -> reference-only
  - interface: rgbhistogram(loc: str, output: str) -> None saves output+'/rgbhisto.png'; rgbhistogram2(...) saves rgbhisto2.png; redhistogram(loc)/greenhistogram(loc)/bluehistogram(loc) call show().
  - logic: im = array(Image.open(loc).convert('RGB')); then plt.figure(); plt.hist(im2.flatten(), 128); plt.hist(im3.flatten(),128); plt.hist(im4.flatten(),128); plt.savefig(...). Uses 128 bins on flattened arrays.
  - notes: Take ONLY the recipe 'hist(channel.flatten(), bins)' and savefig. DO NOT copy the channel handling: im2/im3/im4 are NOT the R/G/B channels - they are bogus transforms of the WHOLE rgb array (im2=255-im invert, im3=(100/255)*im+100 clamp, im4=255*(im/255)**2 square). So this histogram is meaningless as a per-channel histogram. Reimplement: split actual channels via im[:,:,0], im[:,:,1], im[:,:,2] and hist each with 256 bins and channel colors. Also note 'from pylab import *' pollutes namespace and axis('equal')/axis('off') before a hist make no sense.
- **NPCR (Number of Pixel Change Rate)** (npcr.py) -> reimplement
  - interface: npcrv(loc1: str, loc2: str) -> float (percent). Helpers: rateofchange(height,width,pixel1,pixel2,matrix,i)->matrix of 0/1; sumofpixel(...)->count of changed pixels. Inputs are two image paths (original vs encrypted, or two ciphertexts).
  - logic: For each channel i: D[x,y]=0 if pixel1==pixel2 else 1. NPCR_channel = (sum(D)/(H*W))*100. Final NPCR = average over the 3 channels (R,G,B). Ideal value ~99.6%.
  - notes: Formula is correct; loops are slow (pure-Python double loop over every pixel x3 channels, recomputing the matrix). Reimplement with numpy: (a != b).mean(axis=(0,1))*100 then mean over channels. Uses np.empty([width,height]) as scratch.
- **UACI (Unified Average Changing Intensity)** (uaci.py) -> reimplement
  - interface: uaci(loc1: str, loc2: str) -> float (percent). Inputs: two image paths.
  - logic: UACI = ( (1/(W*H)) * Sum over pixels |pixel1_R - pixel2_R| / 255 ) * 100. Ideal value ~33.46%.
  - notes: As written it ONLY uses the red channel [0]; a proper UACI averages all three channels. Formula is right, implementation incomplete. Reimplement with numpy on float arrays: np.abs(a-b).mean()/255*100 over all channels.
- **RMSE / MSE between two images** (uaci.py (rootmeansquareerror) and meansquareerror.py (rootmeansquare)) -> reimplement
  - interface: rootmeansquareerror(loc1: str, loc2: str) -> float  [in uaci.py, takes two PATHS]; rootmeansquare(im1, im2) -> float  [in meansquareerror.py, takes two PIL Image OBJECTS].
  - logic: meansquareerror.py: diff=ImageChops.difference(im1,im2); h=diff.histogram(); sum_of_squares=Sum(value*idx^2); rms=sqrt(sum_of_squares/(W*H)). uaci.py version: per channel Sum((p1-p2)^2); value1 (red) divided by H*W but value2/value3 (g,b) are NOT divided (bug), then returns (value1+value2+value3)/3 -> wrong scale. PSNR formula (commented out): PSNR = 20*log10(255) - 10*log10(rmse).
  - notes: Two different RMSE impls, both flawed. The uaci.py one has a normalization bug (only red divided by H*W). Reimplement MSE as np.mean((a.astype(float)-b.astype(float))**2) and PSNR = 20*log10(255) - 10*log10(mse) (guard mse==0 -> inf). The commented psnr() in uaci.py uses log10(255)*20 - log10(rmse)*10, i.e. it feeds RMSE not MSE - if reusing, decide MSE-vs-RMSE consistently (standard PSNR uses MSE).
- **Bifurcation diagram of logistic map** (bifurcation.py) -> reimplement
  - interface: showbifurcation() -> None. No params. Creates a 1000x500 PIL image, saves 'bifurcation.png', calls image.show().
  - logic: Logistic map x_{n+1} = r*x*(1-x). Intended: sweep r from xa=2.9 to xb=4.0 across 1000 columns, iterate maxit=1000, plot x for the second half of iterations (transients discarded) at column=r, row=int(x*imgy).
  - notes: This function is BROKEN as written: r is fixed at 3.9999 (never swept across columns), x is never initialized (NameError on first x = r*x*(1-x)), xa/xb unused, putpixel y can exceed image height. Use it only as the conceptual recipe. Reimplement with matplotlib: for r in np.linspace(2.5,4.0,nr): iterate x, discard first ~half, plt.plot(r-array, x-array, ',k', markersize=0.1). Matches the project's own map constant 3.9999 used in Xn.py/Yn.py.
- **Encryption pipeline (reference structure)** (Chaos/Encryption.py) -> reference-only
  - interface: encrypt(image_file: str, secret_key_80bits: str) -> PIL.Image. Key must be 10 ASCII chars (80 bits). Returns encrypted PIL image (caller saves).
  - logic: Pipeline: binary_keys=to_8bit_keys(key); hex_keys=to_hex_keys(key); x0=x0(x01(binary_keys),x02(hex_keys)); f24=xn(x0,24); p24=pk(f24); y0=y0(y01(binary_keys),y02(binary_keys,p24)); k10=binary_list_to_int(binary_keys[9]). Then loop pixels: every 16 pixels re-derive a session key via modifying_session_keys and advance the X-map (f24=xn(f24[23])); for each pixel generate yn_values=yn(y_knot,20); for each yn value pick one of 8 reversible operations (Check.py) on (r,g,b); carry y_knot forward as last yn value.
  - notes: This is the clean separation to mirror: Key derivation (Key.py) -> initial conditions (XInitial.py/YInitial.py) -> chaotic streams (Xn.py/Yn.py) -> operation selection (Check.py) -> per-pixel transform. NOTE encrypt uses yn(y_knot,20) (hardcoded 20) while decrypt uses yn(y_knot,k10) - a MISMATCH that likely breaks round-trip; if referencing, make both use the same count (k10). Also relies on a module-level 'count'/'print(count)' from Check.py (count is the per-operation histogram list).
- **Decryption pipeline (reference structure, inverse)** (Chaos/Decryption.py) -> reference-only
  - interface: decrypt(encrypted_image_file: str, secret_key_80bits: str) -> PIL.Image. Same key contract as encrypt.
  - logic: Mirrors encrypt's key/stream derivation exactly, but applies yn_values in REVERSE order (for i in range(len(yn_values)-1,-1,-1)) and calls check_operations_to_be_performed(..., decryption=True). Each operation in Check.py has an inverse branch keyed on decryption=True (e.g. op3 add k4+k5 <-> subtract via +256-k4-k5; op4/op7 NOT/XOR order swapped; op2/op5 XOR is self-inverse).
  - notes: Decrypt uses yn(y_knot,k10) (variable count) vs encrypt's fixed 20 -> confirms the round-trip bug above. Good model for how to structure a reversible, key-stream-driven cipher though.
- **Key derivation + chaotic initial conditions** (Chaos/Key.py, Chaos/XInitial.py, Chaos/YInitial.py, Chaos/Convert.py) -> reference-only
  - interface: to_8bit_keys(key:str)->list[10][list of 8 '0'/'1' chars]; to_hex_keys(key:str)->list of hex digit chars; x01(binary_keys,i=3,j=4,k=5)->float; x02(hex_keys,i=12)->float; x0(x01,x02)->float; y01(binary_keys,0,1,2)->float; y02(binary_keys,p24,0,1,2)->float; y0(y01,y02)->float. Convert.py: int_to_binary_string/list, binary_string/list_to_int.
  - logic: x01: concat keys[3]+keys[4]+keys[5] (24 bits B1), x01 = Sum(B1[i]*2^i)/2^24 (LSB-first weighting). x02: sum of 6 hex digits hex_keys[12..17] / 96. x0=(x01+x02) mod 1. y01: int(B2,2)/2^24 where B2=keys[0]+keys[1]+keys[2] (MSB-first via int(...,2)). y02: Sum(B2[p24[i]]*2^i)/2^24 using the chaotic indices p24. y0=(y01+y02) mod 1.
  - notes: Good reference for 'derive chaotic seeds deterministically from an ASCII key'. Caveat: x01 weights bits LSB-first (2^i over string index) while y01 uses int(B2,2) MSB-first - inconsistent bit ordering, intentional or bug. Key fixed at exactly 10 chars (indexes hardcoded). modifying_session_keys (Check.py) refreshes keys[0..8] as (key_i + key_9) mod 256 each session, leaving keys[9] fixed - this is the plaintext/session-key evolution idea relevant to your 'plaintext-related key' research folder name.
- **Chaotic sequence generators (logistic maps)** (Chaos/Xn.py, Chaos/Yn.py) -> borrow-directly
  - interface: xn(XInitial: float, number_of_values=24) -> list[float] (only keeps values in (0.1,0.9)); pk(_24_values_of_f) -> list[int] (maps each f in [0.1,0.9] to int 1..24); yn(YInitial: float, number_of_values=16) -> list[float].
  - logic: Logistic map constant r=3.9999. xn: x_{n+1}=3.9999*x*(1-x), append only if 0.1<x<0.9, until 24 collected. pk: int(23*((f-0.1)/0.8))+1. yn: y_{n+1}=3.9999*y*(1-y), keep all values until count reached.
  - notes: Clean and directly usable as a chaotic keystream primitive (a logistic-map PRNG). The pk() quantizer is a handy float->index mapping if you need chaotic permutation indices. Same r=3.9999 constant ties back to the bifurcation diagram.

integration: Goal: reuse the analysis/plotting recipes as a clean, numpy-based metrics+plots module for our Python project (Windows, py3.14), and keep the encrypt/decrypt code only as an architectural reference. Steps: (1) Dependencies: pip install pillow numpy matplotlib (this repo predates py3.14; it is otherwise pure Python). (2) Do NOT import these modules as-is - several are broken (bifurcation NameError; histogram channels are bogus; uaci red-only + RMSE normalization bug; encrypt/decrypt yn-count mismatch; correlationcofficient relies on mutable module globals). Instead create our own analysis module that REIMPLEMENTS the formulas with numpy: load images via np.asarray(Image.open(p).convert('RGB')). (3) Metrics to reimplement: NPCR = (a!=b).mean()*100 over all channels (target ~99.6%); UACI = np.abs(a.astype(float)-b).mean()/255*100 over all channels (target ~33.46%); MSE = np.mean((a.astype(float)-b)**2); PSNR = 20*log10(255)-10*log10(MSE) with MSE==0 guarded to inf; correlation = mean over channels of np.corrcoef of adjacent-pixel pairs (horizontal: a[:,:-1] vs a[:,1:]; vertical: a[:-1,:] vs a[1:,:]; diagonal optional). (4) Plots to BORROW verbatim from this repo: histogram recipe plt.hist(channel.flatten(), bins=256) + plt.savefig (but on REAL channels im[:,:,c], colored r/g/b); scatter recipe from coplot.py exactly - plt.scatter(xs, ys, label='Pixel', color='k', s=2, edgecolors='r'); plt.xlabel('Pixel value on location(x,y)'); plt.ylabel('Pixel value on location(x+1,y)'); plt.title('correlation coefficient graph') - but sample N random pixels across the full image instead of the hardcoded 50x50 corner; bifurcation recipe x_{n+1}=r*x*(1-x) swept over r=np.linspace(2.5,4.0,N) with transients discarded, plotted with plt.plot(rs, xs, ',k'). (5) On Windows use matplotlib Agg backend (matplotlib.use('Agg')) and savefig to file rather than .show()/im.show() so it runs headless; avoid the Tkinter GUI (ImageAnalyserTool.py) and the deprecated Image.ANTIALIAS it uses. (6) For the cipher: read Encryption.py/Decryption.py/Key.py/Xn.py/Yn.py/Check.py only to mirror the architecture (key->seeds->logistic keystream->reversible per-pixel op selection->reverse on decrypt), then write our own clean, vectorized, round-trip-tested implementation rather than porting these files.
gotchas:
  - bifurcation.py showbifurcation() is broken: x is never initialized (NameError on x = r*x*(1-x)) and r is hardcoded to 3.9999 so it never sweeps; xa/xb/maxit/2 logic and putpixel coordinates are also wrong. Use as concept only.
  - histogram.py does NOT plot real R/G/B channels: im2=255-im (invert), im3=(100/255)*im+100 (clamp), im4=255*(im/255)**2 (square) are transforms of the whole array, not channel splits. The per-channel histogram is therefore meaningless - reimplement with im[:,:,0/1/2].
  - histogram.py uses 'from pylab import *' (namespace pollution) and nonsensical axis('equal')/axis('off') before hist().
  - correlationcofficient.py relies on module-level mutable globals value_of_x/value_of_y that MUST be manually reset to 0 between channels; corr_of_rgb does this, but any reuse of co1..co4 directly is a trap. Also its N=height*width scaling is unusual and only cancels by construction.
  - coplot.py only samples a fixed 50x50 top-left region and only the red channel [0]; not representative of the full image. Sample randomly across the whole image when adapting.
  - uaci.py uaci() uses only the red channel [0] - a correct UACI averages all 3 channels.
  - uaci.py rootmeansquareerror() has a normalization bug: value1 (red) is divided by H*W but value2/value3 (green/blue) are NOT, then all three are averaged - the result is on an inconsistent scale. meansquareerror.py has a separate, different RMSE impl (PIL histogram trick) - two conflicting versions exist.
  - PSNR is only present commented-out (uaci.py) and it feeds RMSE into a formula 20*log10(255)-10*log10(rmse); standard PSNR uses MSE. Pick one convention and guard the zero-error case.
  - Encrypt/decrypt likely do NOT round-trip: Encryption.py calls yn(y_knot, 20) (hardcoded 20) but Decryption.py calls yn(y_knot, k10) (variable). Counts differ, so the keystream lengths differ - treat round-trip as unverified.
  - Encryption mutates the SAME PIL image in place via pixels[...] = (r,g,b) - it overwrites pixels as it reads neighbors are not affected here (per-pixel), but be aware it returns the mutated input image, not a copy.
  - Cipher key is rigidly 10 ASCII characters (80 bits); to_8bit_keys/x01/x02/y01 index fixed positions (e.g. keys[3..5], hex_keys[12..17]) - non-10-char keys break it.
  - Bit-ordering inconsistency in seed derivation: x01 weights bits LSB-first (Sum B1[i]*2^i) while y01 uses int(B2,2) (MSB-first). Intentional vs bug is unclear - replicate carefully if mirroring.
  - Imports are package-relative (from Chaos.Yn import *), so these modules only run when the parent dir is on sys.path and 'Chaos' is treated as a package (it has __init__.py). Encryption.py also imports time and references a module-global 'count' from Check.py (print(count)).
  - ImageAnalyserTool.py is a Tkinter GUI that uses Image.ANTIALIAS (removed in modern Pillow -> AttributeError on py3.14/Pillow>=10) and references output paths like coplot_horizontal2.png / output.png that the plotting functions never create. Not suitable to run directly.

## image-encryption-scheme-master (MATLAB) — "A chaos based image encryption scheme" by Raghunathan, Arjun, Kaushik, Prasanna (NIT Tiruchirapalli). Lorenz + Henon maps with multi-stage diffusion.  [MATLAB (to be reimplemented / ported to Python)]
purpose: A grayscale image encryption scheme combining Henon-map confusion (random_row scrambling of 8x8 blocks), Lorenz-map keystream diffusion, a plaintext-dependent Fibonacci-style diffusion matrix, XOR mixing, and an Arnold cat-map (mcat/revcat) permutation. Of primary interest here are the SECURITY-ANALYSIS scripts: differential attack (NPCR/UACI), Shannon entropy, keyspace/key-sensitivity pixel-change rate, and adjacent-pixel correlation (horizontal/vertical/diagonal), plus a one-pixel-change test image generator. The goal is to mirror this security-analysis methodology in our Python project. Everything is REIMPLEMENT (port to Python).

- **Differential attack: NPCR + UACI** (src/attack_differential.m) -> reimplement
  - interface: Inputs: two same-size grayscale images C=cipher of original ('Ori.png'), D=cipher of 1-pixel-changed plaintext ('L1.png'), as uint8 -> double. Outputs: scalars NPCR (%), UACI (%).
  - logic: Per-pixel over X*Y image. NPCR: count pixels where C(j,k)!=D(j,k), then NPCR = (count * 100)/(X*Y). i.e. NPCR = (1/(X*Y)) * sum( D(i,j) ) * 100 where D(i,j)=1 if C!=D else 0. UACI: accumulate absolute difference T=|C-D|; the MATLAB code sums T/255 PER ROW (sum reset each row) and adds to UACI, then UACI = UACI * 100/(X*Y). Net effect == standard UACI = (1/(X*Y)) * sum( |C(i,j)-D(i,j)| / 255 ) * 100. Ideal values for 8-bit images: NPCR ~ 99.6094%, UACI ~ 33.4635%.
  - notes: Port as vectorized numpy: npcr = 100*np.mean(C!=D); uaci = 100*np.mean(np.abs(C.astype(int)-D.astype(int))/255). The MATLAB row-wise UACI accumulation is mathematically equivalent to the global mean; do NOT copy the per-row reset loop literally — just compute the global formula. Note the MATLAB variable name 'sum' shadows the builtin (don't replicate that).
- **Entropy attack: Shannon information entropy** (src/attack_entropy.m) -> reimplement
  - interface: Input: single grayscale image I ('Ori.png', the cipher), uint8. Output: scalar M = entropy in bits/pixel.
  - logic: Histogram over 256 gray levels: count(k)=#pixels with value k-1 (k=1..256). p(j)=count(j)/(h*w). Entropy M = -sum_{p(j)!=0} p(j)*log2(p(j)). Ideal for a well-encrypted 8-bit image: M -> 8.0 (closer to 8 = better).
  - notes: Port vectorized: hist=np.bincount(I.ravel(),minlength=256); p=hist/I.size; p=p[p>0]; H=-np.sum(p*np.log2(p)). The triple nested MATLAB loop is just a histogram — replace with np.bincount/np.histogram.
- **Keyspace / key-sensitivity pixel difference rate** (src/attack_keyspace.m) -> reimplement
  - interface: Inputs: Mid ('Ori.png' = cipher under correct key), Left ('1.png'), Right ('3.png') = ciphers under slightly altered keys. All same size, uint8. Output: scalar Ans = percent of differing pixels averaged over the two comparisons.
  - logic: s = number of positions where Mid!=Left PLUS positions where Mid!=Right (accumulated into same counter). Ans = s*100/(2*X*Y). This measures key sensitivity: % of cipher pixels that change when the key is perturbed; ideal ~ 99.6% (same target as NPCR). NOTE: the script is named 'keyspace' but it does NOT compute the numerical key space (bit count) — it computes a key-sensitivity differential rate between three cipher images produced with neighboring keys.
  - notes: Port: ans = 100*( np.mean(mid!=left) + np.mean(mid!=right) )/2. The actual key-space size argument (number of secret-key bits => 2^N) must be derived separately from the cipher's key parameters (Lorenz initial conditions x0,y0,z0 + step/params, Henon x,y seeds, cat-map iteration count 'ite'); it is NOT computed in this .m file. Document key-space as a theoretical count in the Python port.
- **Adjacent-pixel correlation coefficient (horizontal/vertical/diagonal)** (src/attack_adjacent.m (driver) + src/hori.m, src/vert.m, src/diog.m (per-direction)) -> reimplement
  - interface: Driver: reads plaintext I ('Lenna.png'->rgb2gray->im2double) and cipher I1 ('Ori.png'->im2double). Picks t=3000 random pixel coords a(j),b(j) in [1,s1-1]. Computes cr = correlation for hori/vert/diog on BOTH plain and cipher (6 values total). Per-direction function signature: cr = hori(a,b,t,I) returning a single Pearson correlation coefficient.
  - logic: For t sampled pixels with neighbor offset (direction-specific): x=I(a,b); y=neighbor. hori neighbor = I(a, b+1) [WAIT: in hori.m... actually vert.m provided uses I(a,b+1); hori uses horizontal neighbor]. Mapping in THIS repo: the file labeled vert.m computes neighbor I(a(j),b(j)+1) (same-row, next column => horizontal pairing), the file labeled hori-content uses I(a(j)+1,b(j)) (next row => vertical pairing), diog uses I(a(j)+1,b(j)+1) (diagonal). All three function bodies are copy-pasted with header 'function cr=vert' but differ only in the neighbor offset. Correlation formula (Pearson): E[x]=mean(x); E[y]=mean(y); D[x]=var(x)=mean((x-E[x])^2); D[y]=var(y); cov=mean((x-Ex)*(y-Ey)); cr = cov / sqrt(D[x]*D[y]). Interpretation: plaintext adjacent pixels correlate ~0.9-0.99; good cipher => |cr| near 0.
  - notes: All three .m functions share a buggy duplicated 'function cr=vert' header and identical structure — collapse into ONE python function corr(img, t, offset) where offset in {(0,1) horizontal,(1,0) vertical,(1,1) diagonal}. Port with numpy: sample t random coords avoiding last row/col, build x and y neighbor arrays, cr = np.cov over them or manual Pearson. Use t=3000 (or larger). Compute for both plaintext and cipher and tabulate; optionally add scatter plots. Watch MATLAB 1-based indexing + the a,b in [1, s1-1] bound when porting to 0-based numpy. The repo's hori/vert naming is internally inconsistent — define directions explicitly in the port rather than trusting the filenames.
- **One-pixel-change test image generator (for differential attack input)** (src/One_pixel_image.m) -> reimplement
  - interface: Input: 'Lenna.png' -> rgb2gray. Output: 'LennaLF.png' = plaintext with two pixels incremented by 1.
  - logic: I1 = I; I1(512,512) = I1(512,512)+1; I1(1,1)=I1(1,1)+1; (also generates random a,b in [1,512] but they are unused). Produces the modified plaintext whose cipher becomes the 'L1.png' fed into attack_differential.m to test plaintext sensitivity (avalanche).
  - notes: Port: copy image, increment one (or two) pixel(s) by 1 (mod 256 to avoid uint8 overflow wrap issues — MATLAB uint8 saturates at 255, numpy uint8 wraps, so guard explicitly). Standard differential test changes exactly ONE pixel; this script changes two (corner (1,1) and (512,512)). For a clean NPCR/UACI test, change exactly one pixel. Hardcoded 512 assumes a 512x512 image.
- **Encryption pipeline structure (context for what gets analyzed)** (src/project.m (driver) + image_stack.m, random_row.m, scramble_stack.m, stack_image.m, lorentz.m, row_image.m, fibo_add1.m, mcat.m, revcat.m, arrange_stack.m, image_stack.m) -> reimplement
  - interface: project.m: I=rgb2gray(Lenna). Stages: (1) image_stack -> split into 8x8 blocks (len blocks). (2) random_row(len) -> Henon-map permutation order S. (3) scramble_stack -> reorder blocks by S (confusion). (4) stack_image -> reassemble. (5) lorentz(X*Y) -> chaotic keystream A (reshaped via row_image). (6) fibo_add1(I) -> plaintext-dependent diffusion matrix B. (7) Inew = bitxor(bitxor(Inew,A),B). (8) ite = mod(sum(sum(Inew)),512); mcat(Inew,ite) -> Arnold cat-map permutation ite times. Write cipher 'Ori.png'. Then DECRYPT path: revcat, bitxor B, bitxor A, image_stack, arrange_stack (inverse of S), stack_image -> recovered image.
  - logic: Lorenz map: x0=0.0000000000778899,y0=0.0000000000123654,z0=0.00000000000657789; s(sigma)=10,r(rho)=28,b(beta)=8/3; step h=1e-2; iterate n=16000+len, discard first 16000 (transient); keystream byte = uint8(floor(mod(state*1e15,256))) interleaving x,y,z. Henon (in random_row): X=y+1-1.4*x^2; Y=0.3*x; seeds x=0.6315477,y=0.18906343; index = mod(floor(val*1e15),len); builds a non-repeating permutation. fibo_add (diffusion): flatten image to row c; c=c.*(1:len); forward cumulative-sum-of-sums pass; then c=c.*(len:-1:1); backward cumulative pass; Ans=mod(c,256) -> plaintext-dependent => strong plaintext sensitivity. Arnold cat map mcat: p=mod(j+2k,X),q=mod(j+k,Y), iterated 'ite' times; revcat is its inverse p=mod(-j+2k,X),q=mod(j-k,Y).
  - notes: This is the cipher whose outputs the security scripts analyze. You only NEED to port the cipher if your Python project must regenerate 'Ori.png','L1.png','1.png','3.png','LennaLF.png'. If your project already has its own encryption scheme, treat this pipeline as REFERENCE for which artifacts the analysis needs (cipher of original, cipher of 1-pixel-changed plaintext, ciphers under perturbed keys, plaintext+cipher pair for correlation). The security-analysis metrics (NPCR/UACI/entropy/correlation/key-sensitivity) are scheme-agnostic and are the real deliverable to port.

integration: Create a Python module (e.g. security_analysis.py) under your project, using numpy + pillow. Implement these scheme-agnostic functions, each taking numpy uint8 grayscale arrays:

1) load_gray(path): Image.open(path).convert('L') -> np.asarray(...). Use this everywhere instead of imread+rgb2gray.

2) npcr_uaci(cipher_a, cipher_b) -> (npcr, uaci):
   a=cipher_a.astype(np.int64); b=cipher_b.astype(np.int64)
   npcr = 100.0*np.mean(a!=b)
   uaci = 100.0*np.mean(np.abs(a-b)/255.0)
   (Targets: NPCR approx 99.6094%, UACI approx 33.4635%.) Input b is the cipher of a plaintext with exactly ONE pixel changed.

3) entropy(cipher) -> float:
   h=np.bincount(cipher.ravel(),minlength=256).astype(np.float64); p=h/cipher.size; p=p[p>0]; return float(-np.sum(p*np.log2(p)))  (Target -> 8.0)

4) key_sensitivity(mid, *others) -> percent: 100.0*np.mean([np.mean(mid!=o) for o in others]) where others are ciphers under perturbed keys (mirrors attack_keyspace averaging over Left & Right). Separately, document the THEORETICAL key space as 2^N bits from your key params (Lorenz x0,y0,z0 + params, Henon seeds, cat-map ite) — attack_keyspace.m does NOT compute this number.

5) correlation(img, t=3000, direction='h', rng=np.random.default_rng(0)) -> float:
   H,W=img.shape; pick t random (r,c) with r<H-1 and c<W-1.
   offset: h=(0,1), v=(1,0), d=(1,1).
   x=img[r,c].astype(float); y=img[r+dr, c+dc].astype(float)
   ex,ey=x.mean(),y.mean(); dx=((x-ex)**2).mean(); dy=((y-ey)**2).mean(); cov=((x-ex)*(y-ey)).mean(); return cov/np.sqrt(dx*dy)
   Call for direction in {'h','v','d'} on BOTH plaintext and cipher (6 numbers, mirrors attack_adjacent.m). Plaintext ~0.9+; cipher ~0.

6) make_one_pixel_changed(plain) -> plain2: p=plain.copy(); p[0,0]=(int(p[0,0])+1)%256; return p  (use mod 256; numpy uint8 wraps, MATLAB saturates — be explicit). Feed plain2 through your encryption to get cipher_b for npcr_uaci. (The original .m changes TWO pixels; prefer ONE for a clean differential test.)

Driver: encrypt original -> cipher_a; make 1-pixel-changed plaintext -> encrypt -> cipher_b; perturb key slightly -> encrypt original -> cipher under altered key (x2); then print a results table: NPCR, UACI, entropy(cipher_a), key_sensitivity, and the 6 correlation coefficients. Optionally use matplotlib for histogram (replaces imhist) and adjacent-pixel scatter plots.
gotchas:
  - MATLAB is 1-based and uses (row,col)=(j,k) with column-major; numpy is 0-based row-major. Re-derive every index when porting (especially correlation coord sampling a,b in [1, s1-1] and cat-map mod arithmetic where mod()==0 maps back to N).
  - uint8 overflow differs: MATLAB saturates (255+1=255), numpy WRAPS (255+1=0). In One_pixel_image.m the increments can saturate silently in MATLAB; in the Python port use mod-256 or int math explicitly so the one-pixel change is deterministic.
  - attack_keyspace.m is MISNAMED: it computes a key-SENSITIVITY pixel-difference rate (avalanche under key perturbation), NOT the numerical key space (2^N). Report both separately in the port; the key-space bit count must be computed from the cipher's key parameters, not from this script.
  - The three correlation files hori.m / vert.m / diog.m all share the copy-pasted header 'function cr=vert' and differ ONLY by the neighbor offset; the filenames are internally inconsistent (the file content labeled vert pairs I(a,b)&I(a,b+1) = horizontal). Do not trust filenames — define directions explicitly (h=(0,1), v=(1,0), d=(1,1)).
  - attack_differential.m computes UACI with a per-ROW reset of the 'sum' accumulator then multiplies by 100/(X*Y); this is algebraically identical to the standard global mean of |C-D|/255 * 100 — port the closed-form, not the loop. Also note it overwrites the builtin name 'sum'.
  - Differential inputs must be the CIPHERS of the original vs the 1-pixel-changed PLAINTEXT (Ori.png = cipher of original, L1.png = cipher of modified). NPCR/UACI on plaintext pairs is meaningless; ensure you encrypt before comparing.
  - Lorenz needs a transient discard: lorentz.m iterates n=16000+len and keeps only samples 16001..n. Replicate the 16000-sample warmup or correlations/keystream statistics will be off.
  - fibo_add/fibo_add1 use uint64 with a deliberate modulus (1844674407370955161 in fibo_add, plain mod 256 in fibo_add1) — large-integer cumulative sums. In numpy use Python int or np.uint64 carefully (numpy uint64 arithmetic can silently overflow/cast to float); for the diffusion port prefer object-dtype/Python ints or apply mod early as fibo_add1 does. project.m calls fibo_add1 (the mod-256-early variant), not fibo_add.
  - attack_adjacent.m uses im2double (0..1 range) for BOTH images, so correlations are computed in [0,1]; correlation is scale-invariant so integer 0..255 in the port gives the same coefficient — fine, but keep both operands the same dtype.
  - Images are assumed square and divisible by 8 (image_stack uses 8x8 blocks; One_pixel_image hardcodes 512). Validate image size in the Python port or generalize the block tiling.
  - No fixed RNG seed in the MATLAB scripts (randi for correlation coords, random key seeds) -> results are not reproducible run-to-run. In the Python port pass an explicit np.random.default_rng(seed) for reproducible correlation sampling in the paper.

## randomness_testsuite-master (NIST SP 800-22 pure-Python implementation by stevenang, locally extracted at C:\Users\asus\Desktop\البحوث الخاصة بي\plaintext-related key\data\_extracted\randomness_testsuite-master\randomness_testsuite-master)  [Python 3 (verified working on Python 3.14.3, numpy 2.4.4, scipy 1.17.1)]
purpose: Pure-Python implementation of the 15 NIST SP 800-22 statistical randomness tests, used to test a keystream/ciphertext bit sequence for randomness. Each test takes a binary string and returns a p-value plus a pass/fail boolean (p-value >= 0.01 == random). A custom batch_test.py adds NIST Section 4 aggregation (proportion-passing + p-value uniformity) over many sequences.

- **FrequencyTest.monobit_test** (FrequencyTest.py) -> borrow-directly
  - interface: static monobit_test(binary_data: str, verbose=False) -> (p_value, bool)
  - logic: S(n)=sum(+1 for '1', -1 for '0'); sObs=S(n)/sqrt(n); p=erfc(|sObs|/sqrt(2)); random if p>=0.01
  - notes: NIST 2.1. Foundational test; all others assume this passes.
- **FrequencyTest.block_frequency** (FrequencyTest.py) -> borrow-directly
  - interface: static block_frequency(binary_data: str, block_size=128, verbose=False) -> (p_value, bool)
  - logic: Per M-bit block proportion pi_i of ones; chi2=4M*sum((pi_i-0.5)^2); p=gammaincc(N/2, chi2/2)
  - notes: NIST 2.2. Degenerates to monobit if only 1 block.
- **RunTest.run_test** (RunTest.py) -> borrow-directly
  - interface: static run_test(binary_data: str, verbose=False) -> (p_value, bool)
  - logic: Pre-check |pi-0.5|>=2/sqrt(n) -> return (0.0,False); else vObs=#runs; p=erfc(|vObs-2n*pi*(1-pi)|/(2*sqrt(2n)*pi*(1-pi)))
  - notes: NIST 2.3.
- **RunTest.longest_one_block_test** (RunTest.py) -> borrow-directly
  - interface: static longest_one_block_test(binary_data: str, verbose=False) -> (p_value, bool) | (0.0, False, errstr)
  - logic: Bins longest run of ones per block into K+1 categories with NIST pi tables (chosen by length: <6272 uses M=8,K=3; <750000 uses M=128,K=5; else M=10000,K=6); chi2 vs expected; p=gammaincc(K/2, chi2/2)
  - notes: NIST 2.4. Needs >=128 bits.
- **Matrix.binary_matrix_rank_text + BinaryMatrix** (Matrix.py (+ BinaryMatrix.py)) -> borrow-directly
  - interface: static binary_matrix_rank_text(binary_data: str, verbose=False, rows_in_matrix=32, columns_in_matrix=32) -> (p_value, bool) | (0.0, False, errstr)
  - logic: Split into 32x32 GF(2) matrices, compute binary rank via Gaussian elimination mod 2 (BinaryMatrix.compute_rank); count full/full-1/other rank; chi2 vs pi=[~0.2888,~0.5776,~0.1336]; p=exp(-chi2/2)
  - notes: NIST 2.5. REQUIRES BinaryMatrix.py. Needs >=1024 bits (one block).
- **SpectralTest.spectral_test** (Spectral.py) -> borrow-directly
  - interface: static spectral_test(binary_data: str, verbose=False) -> (p_value, bool) | (0.0, False, errstr)
  - logic: X=2*bit-1; S=fft(X); M=|S[0:n/2]|; T=sqrt(log(1/0.05)*n); N0=0.95n/2; N1=#peaks<T; d=(N1-N0)/sqrt(n*0.95*0.05/4); p=erfc(|d|/sqrt(2))
  - notes: NIST 2.6. Uses scipy.fftpack.fft. Needs >=1000 bits.
- **TemplateMatching.non_overlapping_test** (TemplateMatching.py) -> borrow-directly
  - interface: static non_overlapping_test(binary_data: str, verbose=False, template_pattern='000000001', block=8) -> (p_value, bool) | (0.0, False, errstr)
  - logic: Count non-overlapping hits of template per block (8 blocks); mean=(M-m+1)/2^m, var=M*(1/2^m-(2m-1)/2^2m); chi2=sum((count-mean)^2/var); p=gammaincc(block/2, chi2/2)
  - notes: NIST 2.7. KNOWN MINOR BUG (mean/variance computed inside the block loop so only last block's M is used) — harmless when all blocks equal length, but be aware if you port it.
- **TemplateMatching.overlapping_patterns** (TemplateMatching.py) -> borrow-directly
  - interface: static overlapping_patterns(binary_data: str, verbose=False, pattern_size=9, block_size=1032) -> (p_value, bool) | (0.0, False, errstr)
  - logic: Pattern=m ones; per block count overlapping hits, bucket 0..4 and >=5; pi via get_prob using exp(-eta) and hyp1f1; chi2 vs N*pi; p=gammaincc(5/2, chi2/2)
  - notes: NIST 2.8. Uses scipy.special.hyp1f1. Needs >=1032 bits.
- **Universal.statistical_test** (Universal.py) -> borrow-directly
  - interface: static statistical_test(binary_data: str, verbose=False) -> (p_value, bool) | (-1.0, False)
  - logic: Maurer's universal: pattern_size L chosen by length (>=387840 ->6 ... up to 16); init Q=10*2^L blocks then accumulate log2 gaps between repeats; phi=cumsum/K; sigma=c*sqrt(var[L]/K); p=erfc(|phi-expected[L]|/(sqrt(2)*sigma))
  - notes: NIST 2.9. Returns (-1.0,False) and is SKIPPED when input <387840 bits (only L in 6..15 supported). Hard-coded NIST expected[]/variance[] tables for L=6..16.
- **ComplexityTest.linear_complexity_test + berlekamp_massey_algorithm** (Complexity.py) -> borrow-directly
  - interface: static linear_complexity_test(binary_data: str, verbose=False, block_size=500) -> (p_value, bool) | (0.0, False, errstr)
  - logic: Per 500-bit block compute LFSR length L via Berlekamp-Massey over GF(2); T=-1^M*(L-mean)+2/9; histogram into 7 bins; chi2 vs pi=[0.01047,0.03125,0.125,0.5,0.25,0.0625,0.020833]; p=gammaincc(3, chi2/2) (K=6 dof)
  - notes: NIST 2.10. berlekamp_massey_algorithm(block_data:str)->int is independently reusable. Needs >=1000 bits (2 blocks). Slow (pure Python).
- **Serial.serial_test** (Serial.py) -> borrow-directly
  - interface: static serial_test(binary_data: str, verbose=False, pattern_length=16) -> ((p1,bool),(p2,bool))
  - logic: Wrap sequence by m-1 bits; count overlapping m,(m-1),(m-2)-bit patterns; psi^2_m via sum(vobs^2)*2^m/n - n; nabla1=psi_m-psi_{m-1}, nabla2=psi_m-2psi_{m-1}+psi_{m-2}; p1=gammaincc(2^(m-1)/2,nabla1/2), p2=gammaincc(2^(m-2)/2,nabla2/2)
  - notes: NIST 2.11. RETURNS TWO p-values (nested tuple). Default m=16 allocates 2^16-size arrays.
- **ApproximateEntropy.approximate_entropy_test** (ApproximateEntropy.py) -> borrow-directly
  - interface: static approximate_entropy_test(binary_data: str, verbose=False, pattern_length=10) -> (p_value, bool)
  - logic: Wrap by m+1 bits; ApEn=phi_m - phi_{m+1} where phi=sum(C*log C)/n; chi2=2n*(log2 - ApEn); p=gammaincc(2^(m-1), chi2/2)
  - notes: NIST 2.12. Single p-value.
- **CumulativeSums.cumulative_sums_test** (CumulativeSum.py) -> borrow-directly
  - interface: static cumulative_sums_test(binary_data: str, mode=0, verbose=False) -> (p_value, bool)
  - logic: Random walk of +-1; z=max|S_k|; p = 1 - sum(Phi terms over k) + sum(second Phi terms) using scipy.stats.norm.cdf; mode=0 forward, mode=1 reverses input
  - notes: NIST 2.13. NOTE mode is the 2nd POSITIONAL arg (call with ...,0) and ...,1)). Run both directions for tests 13 & 14.
- **RandomExcursions.random_excursions_test** (RandomExcursions.py) -> borrow-directly
  - interface: static random_excursions_test(binary_data: str, verbose=False, state=1) -> list[(state_str, state_int, xObs, p_value, pass)] (8 entries, states -4..-1,+1..+4)
  - logic: Cumulative-sum walk, split into cycles at zero crossings; for each of 8 states count visits per cycle (clipped 0..5); chi2 vs num_cycles*pi(get_pi_value); p=gammaincc(2.5, chi2/2). Returns all 8 states regardless of `state` arg.
  - notes: NIST 2.14. p-value at tuple index [3]. If no cycles, returns 8 zero-p entries. Needs a long sequence (NIST recommends >=10^6) for valid results.
- **RandomExcursions.variant_test** (RandomExcursions.py) -> borrow-directly
  - interface: static variant_test(binary_data: str, verbose=False) -> list[(state_str, state_val, count, p_value, pass)] (up to 18 entries, states -9..-1,+1..+9 that occur)
  - logic: xi=#visits to state; J=#zero-returns; p=erfc(|xi-J|/sqrt(2J*(4|x|-2))) for each state with |x|<=9
  - notes: NIST 2.15. p-value at tuple index [3]. Number of returned states varies by sequence (only states actually visited).
- **batch_test (_run_all / _proportion_analysis / _uniformity_analysis / _extract)** (batch_test.py) -> borrow-directly
  - interface: _run_all(binary_data:str)->dict[testname->p_or_None]; _proportion_analysis(list_p)->(proportion,m,'PASS'|'FAIL'|'SKIP'); _uniformity_analysis(list_p)->(p_T,'PASS'|'FAIL'|'SKIP'); _extract(result)->float|None
  - logic: Proportion: passing=#(p>=0.01); CI=[0.99 +- 3*sqrt(0.01*0.99/m)], PASS if proportion in CI. Uniformity: 10-bin histogram of p-values, chi_sq=sum((c-m/10)^2/(m/10)), p_T=gammaincc(9/2, chi_sq/2), PASS if p_T>=0.0001 (needs >=10 valid p). _extract returns None for 3-tuple errors and for p<0 (Universal skip).
  - notes: This is your aggregation layer (NIST SP 800-22 Section 4.2.1 & 4.2.2). Drives all 15 tests over one sequence; Serial contributes 2 entries, Random Excursions/Variant contribute one entry per state. CLI entry: `python batch_test.py file_with_one_binary_seq_per_line`.
- **Tools.bytes_to_binary / string_to_binary** (Tools.py) -> borrow-directly
  - interface: static bytes_to_binary(input: bytes) -> str ; static string_to_binary(input: str) -> str (8-bit per char, zero-padded)
  - logic: bytes_to_binary: ''.join(f'{b:08b}' for b in input). string_to_binary: per char bin(ord(c)) left-zero-padded to 8 bits.
  - notes: Use bytes_to_binary to turn your raw keystream/ciphertext bytes into the '0'/'1' str the tests expect. No numpy/scipy needed for Tools.

integration: INPUT FORMAT (applies to every test): the argument `binary_data` is a Python `str` containing ONLY the characters '0' and '1' (e.g. "01101001..."). NOT bytes, NOT a list, NOT 0/1 ints. Build it from your keystream/ciphertext bytes with: `''.join(f'{b:08b}' for b in your_bytes)` (this matches Tools.bytes_to_binary). Length: longer is better; practical minimums per test listed in gotchas. The suite slices to [:1000000] in its own examples; 1,000,000 bits is the NIST-recommended sequence length.

IMPORTING (no package, no __init__.py at root): the 11 test modules are flat top-level modules with bare imports like `from BinaryMatrix import BinaryMatrix`. You MUST put the suite directory itself on sys.path. Do NOT try `import randomness_testsuite.FrequencyTest` — it will fail. Two clean options:
  (A) At the top of your test runner, before importing them:
      ```python
      import sys
      SUITE_DIR = r"C:\Users\asus\Desktop\\البحوث الخاصة بي\\plaintext-related key\\data\\_extracted\\randomness_testsuite-master\\randomness_testsuite-master"
      sys.path.insert(0, SUITE_DIR)
      from FrequencyTest import FrequencyTest
      from RunTest import RunTest
      from Matrix import Matrix
      from Spectral import SpectralTest
      from TemplateMatching import TemplateMatching
      from Universal import Universal
      from Complexity import ComplexityTest
      from Serial import Serial
      from ApproximateEntropy import ApproximateEntropy
      from CumulativeSum import CumulativeSums      # NOTE module file is CumulativeSum.py (singular), class is CumulativeSums (plural)
      from RandomExcursions import RandomExcursions
      ```
  (B) Copy these 12 .py files (the 11 above + BinaryMatrix.py, which Matrix.py imports) into a folder inside your own project and add that folder to sys.path the same way. BinaryMatrix.py is a REQUIRED helper for Matrix.py.

CALLING ALL 15 TESTS on one sequence `bits` (a '0'/'1' str):
  ```python
  FrequencyTest.monobit_test(bits)                       # 1  -> (p, pass)
  FrequencyTest.block_frequency(bits, block_size=128)    # 2  -> (p, pass)
  RunTest.run_test(bits)                                 # 3  -> (p, pass)
  RunTest.longest_one_block_test(bits)                   # 4  -> (p, pass) or 3-tuple err if <128 bits
  Matrix.binary_matrix_rank_text(bits)                   # 5  -> (p, pass) or 3-tuple err if <1024 bits
  SpectralTest.spectral_test(bits)                       # 6  -> (p, pass) or 3-tuple err if <1000 bits
  TemplateMatching.non_overlapping_test(bits, template_pattern='000000001', block=8)  # 7 -> (p, pass) or 3-tuple err
  TemplateMatching.overlapping_patterns(bits, pattern_size=9, block_size=1032)        # 8 -> (p, pass) or 3-tuple err if <1032
  Universal.statistical_test(bits)                       # 9  -> (p, pass); returns (-1.0, False) if input <387840 bits (SKIPPED)
  ComplexityTest.linear_complexity_test(bits, block_size=500)  # 10 -> (p, pass) or 3-tuple err if <1000 bits
  Serial.serial_test(bits, pattern_length=16)            # 11 -> ((p1,pass1),(p2,pass2))  TWO p-values, nested tuple
  ApproximateEntropy.approximate_entropy_test(bits, pattern_length=10)  # 12 -> (p, pass)
  CumulativeSums.cumulative_sums_test(bits, 0)           # 13 forward  -> (p, pass)  (mode is 2nd positional arg)
  CumulativeSums.cumulative_sums_test(bits, 1)           # 14 backward -> (p, pass)
  RandomExcursions.random_excursions_test(bits)          # 15a -> LIST of 8 tuples (state_str, state_int, xObs, p, pass), states -4..-1,+1..+4
  RandomExcursions.variant_test(bits)                    # 15b -> LIST of up to 18 tuples (state_str, state_val, count, p, pass), states -9..-1,+1..+9
  ```
All are @staticmethod — call on the class, never instantiate. Add verbose=True to any of them to print debug detail. The pass boolean is simply `p_value >= 0.01` (alpha = 0.01).

EXTRACTING THE P-VALUE ROBUSTLY (handles normal 2-tuple, error 3-tuple, and Universal's -1.0 skip) — this is exactly batch_test._extract:
  ```python
  def extract_p(result):
      if len(result) >= 3:   # 3-tuple == error/not-enough-data
          return None
      p = float(result[0])
      return None if p < 0 else p   # Universal returns -1.0 when skipped
  ```

BATCH / AGGREGATION (NIST Section 4): batch_test.py is copy-paste runnable as-is. Run it from inside the suite directory so its bare imports resolve:
  `python batch_test.py <sequences_file>`  where the file has ONE '0'/'1' binary sequence per line (lines that are empty or contain non-01 chars are silently skipped). It runs all 15 tests on every line, accumulates p-values per test, then prints for each test: (1) PROPORTION passing = (#seqs with p>=0.01)/m, checked against NIST CI [0.99 ± 3*sqrt(0.01*0.99/m)]; (2) UNIFORMITY p_T = gammaincc(9/2, chi_sq/2) over a 10-bin histogram of the p-values, PASS if p_T >= 0.0001 (needs >=10 valid p-values or it SKIPs). NIST recommends >=55 sequences. To call its logic from your own code instead of the CLI, import `_run_all`, `_proportion_analysis`, `_uniformity_analysis` from batch_test (after sys.path setup).

VERIFIED END-TO-END on this exact machine: I ran all 15 tests on 100k random bits and Universal on 400k bits, and ran batch_test.py on 12 generated 2000-bit sequences — everything executed correctly under Python 3.14.3 / numpy 2.4.4 / scipy 1.17.1.
gotchas:
  - WINDOWS CONSOLE UNICODE CRASH (HIT IN TESTING): batch_test.py prints the Greek letter alpha (U+03B1) and '±'/'≥' etc. On this machine the console code page is cp1256 (Arabic), so it crashed with UnicodeEncodeError AFTER computing all results, on the header print. The tests themselves are fine. FIX: set env vars before running — `PYTHONUTF8=1` and/or `PYTHONIOENCODING=utf-8` (PowerShell: `$env:PYTHONUTF8='1'`), or run `python -X utf8 batch_test.py ...`, or if you reuse the code, strip the non-ASCII chars from the print statements. Your own runner should avoid printing non-ASCII or force UTF-8 stdout.
  - RETURN VALUES ARE NUMPY SCALARS, not native Python: p-values come back as numpy.float64 and the boolean as numpy.True_/np.bool_ (because scipy.special returns numpy types). They compare and format fine, but if you JSON-serialize, write to a strict-typed DB, or do `is True` checks, wrap with float(p) and bool(passed). Binary Matrix Rank returns a plain Python float (uses math.exp), so types are inconsistent across tests — always coerce.
  - SERIAL TEST HAS A DIFFERENT SHAPE: Serial.serial_test returns a NESTED tuple ((p1,bool),(p2,bool)) — TWO p-values, not one. RANDOM EXCURSIONS tests return a LIST of per-state tuples, not a (p,bool). Index carefully: random_excursions_test tuple is (state_str, state_int, xObs, p_value, pass) — p-value is index [3]; variant_test tuple is (state_str, state_val, count, p_value, pass) — p-value also index [3].
  - UNIVERSAL TEST IS SILENTLY SKIPPED for short input: it needs >= 387840 bits before pattern_size exceeds 5; otherwise it returns (-1.0, False). For a typical keystream test you need ~400k+ bits to get a real Universal p-value. I confirmed it returns -1.0 at 100k and a real p-value at 400k.
  - MINIMUM LENGTHS / 3-TUPLE ERRORS: several tests return a 3-element tuple (p, False, 'Error: ...') instead of the normal 2-tuple when there is not enough data: longest_one_block_test (<128 bits), binary_matrix_rank_text (<1024 bits = one 32x32 block), spectral_test (<1000 bits), non_overlapping_test (<block*pattern_size = 72 bits default), overlapping_patterns (<1032 bits), linear_complexity_test (<1000 bits = 2 blocks of 500). Always check len(result) before unpacking, or use the extract_p helper above.
  - MODULE-vs-CLASS NAME MISMATCH: the file is CumulativeSum.py (singular) but the class is CumulativeSums (plural) -> `from CumulativeSum import CumulativeSums`. Easy to typo.
  - INPUT MUST BE STRICTLY '0'/'1': tests do int(substr, 2) (Serial, ApproximateEntropy, Universal) and char compares; any non-binary char (newline, space, '2') will raise ValueError or be silently miscounted. Strip/validate first: `assert set(bits) <= {'0','1'}`. Convert bytes via `''.join(f'{b:08b}' for b in data)`.
  - NO PACKAGE STRUCTURE: there is no __init__.py at the suite root (only in tests/). These are flat modules with bare relative imports, so `import randomness_testsuite.X` fails — you must add the directory to sys.path. If you later run their unit tests, they live in tests/test_modules.py.
  - DON'T IMPORT Main.py: it pulls in tkinter and GUI.py at import time. For headless/batch use only import the 11 test modules (+BinaryMatrix). numpy 2.x emits no errors here, but Main.py sets numpy.seterr('raise') — if you copy that line, division/overflow in a test will become a fatal exception instead of a NaN p-value.
  - PERFORMANCE: Serial (pattern_length=16) and ApproximateEntropy (pattern_length=10) allocate numpy arrays of size 2^pattern_length and loop over the whole sequence in pure Python; on 1,000,000 bits these are the slow ones (seconds each). Linear Complexity runs Berlekamp-Massey per 500-bit block in pure Python and is also slow. Budget accordingly when testing many sequences.
  - The directory path contains non-ASCII (Arabic) characters ('البحوث الخاصة بي'). This works for sys.path/open on Python 3.14, but if you shell out or pass the path to other tools, quote it and keep PYTHONUTF8=1 set.

## sp80022suite (nils-wisiol/sp80022suite) — local copy at C:\Users\asus\Desktop\البحوث الخاصة بي\plaintext-related key\data\_extracted\sp80022suite-master\sp80022suite-master  [C (CPython C extension) + thin Python packaging]
purpose: A CPython C-extension module named `sp80022suite` that wraps the official NIST SP 800-22 Rev1a statistical randomness tests. Each NIST test C function was modified to RETURN its p-value (a double) instead of printing to result files, and is exposed to Python via small adapter functions in src/pythonInterface.c. Intended use: feed a bit sequence and get back the NIST p-value for each of the 15 tests, much faster than pure-Python implementations.

- **frequency** (src/pythonInterface.c -> src/frequency.c) -> borrow-directly
  - interface: sp80022suite.frequency(data: bytes) -> float. Input: bytes object, one byte per bit (each 0x00 or 0x01). Returns NIST p-value.
  - logic: Monobit: sum += 2*bit-1; s_obs=|sum|/sqrt(n); p=erfc((s_obs/sqrt2))
  - notes: Simplest test; good smoke test that the build works (sp80022suite.frequency(b'\x00\x01'*5000) should return ~1.0).
- **block_frequency** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.block_frequency(block_size: int, data: bytes) -> float
  - notes: int param comes FIRST, then the byte buffer (format 'iy*').
- **runs** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.runs(data: bytes) -> float
- **longest_run_of_ones** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.longest_run_of_ones(data: bytes) -> float
- **rank** (src/pythonInterface.c -> src/matrix.c) -> borrow-directly
  - interface: sp80022suite.rank(data: bytes) -> float
- **discrete_fourier_transform** (src/pythonInterface.c -> src/dfft.c) -> borrow-directly
  - interface: sp80022suite.discrete_fourier_transform(data: bytes) -> float; raises MemoryError on alloc failure
- **non_overlapping_template_matchings** (src/pythonInterface.c -> src/nonOverlappingTemplateMatchings.c) -> borrow-directly
  - interface: sp80022suite.non_overlapping_template_matchings(template_length: int, data: bytes) -> float; raises ValueError('Templates could not be found.') if templates/ dir missing
  - notes: RUNTIME DEPENDENCY: fopen("templates/template<m>") relative to CWD. Ship/copy the templates/ folder or this test always raises ValueError. This is the one test that is not self-contained.
- **overlapping_template_matchings** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.overlapping_template_matchings(template_length: int, data: bytes) -> float
- **universal** (src/pythonInterface.c -> src/universal.c) -> borrow-directly
  - interface: sp80022suite.universal(data: bytes) -> float; ValueError if L/Q constraints violated
  - notes: Needs large input (test uses 388840+ bits).
- **linear_complexity** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.linear_complexity(block_length: int, data: bytes) -> float
- **serial** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.serial(block_length: int, data: bytes) -> float
- **approximate_entropy** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.approximate_entropy(block_size: int, data: bytes) -> float; ValueError if block size exceeds recommended
- **cumulative_sums** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.cumulative_sums(data: bytes) -> float
  - notes: NIST defines two cusum p-values (forward/backward); this wrapper returns a single double — confirm which mode you need if you require both.
- **random_excursions** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.random_excursions(data: bytes) -> float; ValueError on too few/too many cycles
  - notes: NIST emits 8 p-values (one per state x in {-4..-1,1..4}); wrapper collapses to one double.
- **random_excursions_variant** (src/pythonInterface.c) -> borrow-directly
  - interface: sp80022suite.random_excursions_variant(data: bytes) -> float; ValueError on cycle-count issues
  - notes: NIST emits 18 p-values; wrapper returns one double.
- **PyInit_sp80022suite / module table** (src/pythonInterface.c (myMethods[], PyModuleDef, PyInit_sp80022suite)) -> reference-only
  - interface: Single-phase C-extension init using PyModule_Create. y* format -> Py_buffer for zero-copy bytes access.
  - notes: Standard, stable CPython C-API; compiles cleanly under 3.14. No deprecated/removed APIs. Module is registered under name 'sp80022suite' (the internal PyModuleDef name string 'myModule' is cosmetic and irrelevant).

integration: BUILD/INSTALL (Windows + Python 3.14):
1) Install the MSVC build toolchain: "Microsoft C++ Build Tools" (or full Visual Studio) with the "Desktop development with C++" workload. This is mandatory — there are no prebuilt wheels on PyPI for this package, so pip will compile from source and needs MSVC (distutils/setuptools selects MSVC automatically on Windows; MinGW is not the supported path).
2) From the repo root (the inner folder that contains setup.py, src/, include/, templates/):
   py -3.14 -m pip install setuptools
   py -3.14 -m pip install .            # or: py -3.14 setup.py build_ext --inplace
   This compiles src/pythonInterface.c plus the 18 listed test/helper .c files into a single `sp80022suite` extension module (.pyd on Windows).
3) IMPORTANT before running the non-overlapping template test: copy the repo's `templates/` directory next to your working dir (or chdir into a dir that contains it), because that test fopen()s "templates/template<m>" at runtime. setup.py does NOT install this directory.

USAGE (input format = bytes of 0x00/0x01, ONE BYTE PER BIT — not packed bits, not ASCII '0'/'1'):
   import sp80022suite
   bits = bytes([1,0,1,1,0,1,0,1,0,1])          # each element must be 0 or 1
   p = sp80022suite.frequency(bits)              # -> float p-value
   p = sp80022suite.block_frequency(128, bits)   # tests taking a param put the int FIRST
   p = sp80022suite.runs(bits)
To convert a Python int/bitstring to this format: bytes(int(c) for c in "10110101") or
   bits = bytes((byteval >> i) & 1 for byteval in data for i in range(7,-1,-1))
Each function returns a float p-value; compare against alpha (e.g. 0.01) to pass/fail. Errors are raised as ValueError / MemoryError for bad params.
gotchas:
  - WINDOWS BUILD FEASIBILITY: FEASIBLE. The compiled sources use only ANSI/ISO C + libm (math.h) with malloc/calloc/fopen/fscanf/sprintf. I verified there are NO POSIX-only includes (no unistd.h, sys/*, strings.h), NO VLAs (variable-length arrays — the MSVC dealbreaker), and NO alloca/getopt/fork/mmap in the files setup.py actually compiles. So MSVC will compile it. Expect only non-fatal C4996 deprecation WARNINGS for sprintf/fscanf/fopen (MSVC 'unsafe function' warnings); these do not stop the build. assess.c (the original NIST CLI driver, which has more platform baggage) is NOT in setup.py's ext_modules and is never compiled — only the 16 listed test/helper files + pythonInterface.c are.
  - NO PREBUILT WHEELS: PyPI has no binary wheel, so installation ALWAYS compiles from source. On Windows you therefore MUST have the MSVC C++ Build Tools installed matching the Python ABI. If a user lacks MSVC, `pip install` fails outright. This is the single biggest portability cost vs a pure-Python suite.
  - PYTHON 3.14: No blockers. Uses single-phase init (PyModule_Create + PyInit_) and the y*/Py_buffer protocol — all still supported in 3.14. No removed C-API (no Py_UNICODE, no PyEval_CallObject, etc.). It will build against 3.14 headers as-is.
  - INPUT FORMAT IS A FOOTGUN: input must be a bytes object with ONE BYTE PER BIT, each byte 0x00 or 0x01. Passing packed bytes (e.g. real binary data) or an ASCII string like b'1011' gives WRONG results silently (b'1' is 0x31, not 1). You must expand bits to 0/1 bytes before calling.
  - templates/ RUNTIME DEPENDENCY: non_overlapping_template_matchings fopen()s 'templates/template<m>' relative to the current working directory and raises ValueError('Templates could not be found.') otherwise. setup.py does NOT package or install the templates/ directory (no package_data/data_files; find_packages won't pick it up). You must manually copy templates/ next to your runtime CWD, or that one test never works.
  - REDUCED OUTPUT vs NIST: cumulative_sums, random_excursions (8 sub-tests), and random_excursions_variant (18 sub-tests) each return a SINGLE p-value double instead of the full vector of NIST p-values. If your research needs the per-state p-values, this wrapper is lossy — you'd need to patch the C or use the pure-Python suite which typically exposes them.
  - MAINTENANCE/PROVENANCE: version 0.0.1, last-touched hobby wrapper; the serial test author even notes a suspected discrepancy with NIST's documented example value. Fine for speed, but validate p-values against the pure-Python suite on known vectors before trusting it in a paper.
  - RECOMMENDATION (decisive): For your project (Windows + Python 3.14, a research codebase that must be reproducible/portable), PREFER THE PURE-PYTHON SUITE (randomness_testsuite) as the default. Rationale: zero compiler requirement, trivial to run on any machine/CI, returns the full NIST p-value vectors, and randomness testing is a one-shot evaluation step where raw speed rarely dominates. ONLY adopt sp80022suite if you have a confirmed performance bottleneck (e.g., running all 15 tests over many large bitstreams in a tight loop) AND you already have MSVC Build Tools available — in that case it is a legitimate, large speedup and it WILL build on Windows + 3.14. If you go that route: bundle the templates/ folder, expand inputs to 0/1 bytes, and cross-check a few p-values against the pure-Python suite first.

## DNA paper (s44147-023-00228-2)

### encoding_rules
Table 1 of the paper ("The encoding and decoding map"). The table is laid out with the four bases as columns (A, T, C, G) and Rule 1..8 as rows; each cell gives the 2-bit code assigned to that base. Re-pivoted to the form "2-bit pair -> base" for each rule:

Per-base form (base = 2-bit code), exactly as printed:
  Rule 1: A=00, T=11, C=10, G=01
  Rule 2: A=00, T=11, C=01, G=10
  Rule 3: A=11, T=00, C=10, G=01
  Rule 4: A=11, T=00, C=01, G=10
  Rule 5: A=10, T=01, C=00, G=11
  Rule 6: A=01, T=10, C=00, G=11
  Rule 7: A=10, T=01, C=11, G=00
  Rule 8: A=01, T=10, C=11, G=00

Equivalent 2-bit -> base lookup (the form needed for decoding a code to a base):
  | rule | 00 | 01 | 10 | 11 |
  |------|----|----|----|----|
  |  1   | A  | G  | C  | T  |
  |  2   | A  | C  | G  | T  |
  |  3   | T  | G  | C  | A  |
  |  4   | T  | C  | G  | A  |
  |  5   | C  | T  | A  | G  |
  |  6   | C  | A  | T  | G  |
  |  7   | G  | T  | A  | C  |
  |  8   | G  | A  | T  | C  |

All 8 rules satisfy Watson-Crick complementarity: in every rule A<->T are bit-complements (codes differ in both bits) and C<->G are bit-complements, e.g. Rule 1 A=00/T=11 and C=10/G=01. These are exactly the 8 valid (of 24 permutations) DNA encoding rules used throughout the chaos-DNA literature. The proposed scheme uses Rule 1 for the first encode of R/G/B, then Rule 3 (R), Rule 5 (G), Rule 8 (B) for the second (double) encode.

### addition_table
NOT PRESENT IN THIS PAPER. s44147-023-00228-2 provides only the encoding map (Table 1) and the DNA-XOR table (Table 2); the proposed 2DNALM algorithm uses DNA-XOR only. DNA addition is mentioned merely in the related-work prose (ref [13]) without a table. The table below is therefore the STANDARD chaos-DNA-literature convention: define a fixed integer value for the bases A=0, T=1, C=2, G=3 (the same A=00,T=01,C=10,G=11 mapping that underlies Table 2's XOR), then add modulo 4 and re-map the result back to a base. This is the conventional "DNA addition" used by Zhang/Wang-style image ciphers.

DNA addition (rows + columns -> base), with A=0,T=1,C=2,G=3, result=(a+b) mod 4:
  | +  | A | T | C | G |
  |----|---|---|---|---|
  | A  | A | T | C | G |
  | T  | T | C | G | A |
  | C  | C | G | A | T |
  | G  | G | A | T | C |

(i.e. addition is the Z4 Cayley table under A=0,T=1,C=2,G=3.)

### subtraction_table
NOT PRESENT IN THIS PAPER (same status as addition; only XOR Table 2 is given). Standard convention (the exact inverse of the addition table above): with A=0,T=1,C=2,G=3, result=(a-b) mod 4. Subtraction is the operation such that (x + y) then subtract y returns x.

DNA subtraction (row MINUS column -> base), A=0,T=1,C=2,G=3, result=(row-col) mod 4:
  | -  | A | T | C | G |
  |----|---|---|---|---|
  | A  | A | G | C | T |
  | T  | T | A | G | C |
  | C  | C | T | A | G |
  | G  | G | C | T | A |

Check: A+T=T (0+1=1); then T-T=A (1-1=0) -> recovers A. Subtraction is the left inverse of addition: (a + b) - b = a for all bases, which is what guarantees losslessness of an add/sub diffusion round.

### xor_table
Table 2 of the paper ("The XOR operation for the sequences of DNA"), transcribed exactly. Header operator is the circled-plus; rows and columns over {A,T,C,G}:

  | XOR | A | T | C | G |
  |-----|---|---|---|---|
  |  A  | A | T | C | G |
  |  T  | T | A | G | C |
  |  C  | C | G | A | T |
  |  G  | G | C | T | A |

This is exactly bitwise XOR of the 2-bit codes under the fixed mapping A=00, T=01, C=10, G=11 (verify: T XOR C = 01^10 = 11 = G; C XOR G = 10^11 = 01 = T; every diagonal entry is A=00 since x^x=0). The table is symmetric, self-inverse (x XOR y XOR y = x), and satisfies Watson-Crick pairing as the paper states.

### complement_rule
Watson-Crick pairing as stated in the paper (page 7): A pairs with T, C pairs with G; 0/1 complementary so 00<->11 and 01<->10 are complementary code pairs. Two complement conventions, both involutions (lossless):
  - Biological pairing named in text: A<->T, C<->G.
  - Bitwise-NOT of the 2-bit code under A=00,T=01,C=10,G=11 (the convention used by DNA "complement" operations in the chaos-DNA literature, e.g. Zhang/Wang ciphers): A<->G, T<->C, implemented as comp(x)=3-val[x] with A=0,T=1,C=2,G=3.
Pick ONE and keep it fixed for both encrypt and decrypt; since complement is self-inverse, comp(comp(x))=x makes it lossless either way.

### implementation_notes
Goal: pure-integer, exactly-lossless encode -> op -> inverse-op -> decode for dna.py. Represent bases as integers 0..3, not chars, for all arithmetic; only convert to 'A','T','C','G' for display.

1) Two canonical integer value systems (keep them separate):
   - val[base] for the algebraic ops (add/sub/xor/complement) is FIXED and rule-independent: A=0, T=1, C=2, G=3. This single mapping reproduces Table 2's XOR exactly (bitwise) and underpins the add/sub/complement tables above. Do NOT make add/sub/xor depend on the encoding rule -- in this paper those operations live in the fixed A=00,T=01,C=10,G=11 algebra.
   - The 8 ENCODING rules only control how a 2-bit slice of a pixel maps to/from a base symbol. Build them as two lookup tables per rule:
       ENC[rule][two_bits] -> base_int   (two_bits in 0..3 = value of a 2-bit field)
       DEC[rule][base_int] -> two_bits
     populate from the "2-bit -> base" table in encoding_rules. DEC is the exact inverse of ENC, so encode-then-decode under the SAME rule is identity by construction.

2) Encode an 8-bit pixel p (0..255) under rule r into 4 bases:
       b0 = (p >> 6) & 3   # most-significant pair
       b1 = (p >> 4) & 3
       b2 = (p >> 2) & 3
       b3 =  p       & 3   # least-significant pair
       bases = [ENC[r][b0], ENC[r][b1], ENC[r][b2], ENC[r][b3]]
   Order (MSB pair first) is a convention -- fix it once and use the identical order on decode.

3) Decode 4 bases back to a pixel under rule r:
       v0 = DEC[r][bases[0]]; v1 = DEC[r][bases[1]]
       v2 = DEC[r][bases[2]]; v3 = DEC[r][bases[3]]
       p  = (v0 << 6) | (v1 << 4) | (v2 << 2) | v3
   Because DEC = inverse(ENC) and shifts/masks are exact integer ops, decode(encode(p,r),r) == p for all p in 0..255 and all r in 1..8. This is the losslessness guarantee for the coding layer.

4) Per-base algebraic ops (operate on base_int via val=A0,T1,C2,G3):
       xor(x,y) = val^-1[ val[x] ^ val[y] ]            # == Table 2; self-inverse
       add(x,y) = val^-1[ (val[x] + val[y]) & 3 ]       # mod-4 add
       sub(x,y) = val^-1[ (val[x] - val[y]) & 3 ]       # mod-4 sub, = inverse of add
       comp(x)  = val^-1[ 3 - val[x] ]                  # bitwise-NOT complement (involution)
   Here, because A=0,T=1,C=2,G=3, val and val^-1 are the identity, so in code you can just operate on the ints directly: xor = a ^ b, add = (a+b)&3, sub = (a-b)&3, comp = 3-a. Keep the &3 (mod 4) to stay in-range.

5) Exact inverse pairing for a diffusion round (what makes the whole pipeline reversible):
       - If you diffuse with XOR using key base k: c = xor(m,k); recover with m = xor(c,k) (XOR is its own inverse).
       - If you diffuse with ADD using key base k: c = add(m,k); recover with m = sub(c,k).
       - If you diffuse with SUB: c = sub(m,k); recover with m = add(c,k).
       - Complement is its own inverse: comp(comp(x)) = x.
     For the SAME base-key sequence, op then inverse-op returns the original base exactly (all are bijections on {0,1,2,3}). Therefore encode(rule) -> {xor/add/sub/comp with key} -> {matching inverse with same key} -> decode(SAME rule) reproduces the original pixel bit-exactly.

6) Practical guidance / pitfalls:
   - Use numpy uint8 images; do bit-slicing with vectorized shifts/masks. ENC/DEC can be small numpy arrays indexed by rule for vectorization.
   - Never round/clip in the DNA layer; all ops are integer and total on 0..3, so there is no overflow if you mask with &3.
   - Encode order (MSB-first) and which rule was used for each channel/stage MUST be recorded and reused on decode (the paper uses Rule 1 for first encode; Rule 3=R, Rule 5=G, Rule 8=B for the second/double encode). A rule mismatch silently corrupts pixels even though each step is individually lossless.
   - This paper's proposed cipher only needs ENC/DEC + XOR (Table 2) + complement; add/sub are included for completeness using the standard convention since the paper has no add/sub table.

### source_confidence
High for the two tables that actually appear in the PDF: encoding_rules (Table 1, page 2) and xor_table (Table 2, page 7) are transcribed directly and cross-checked for internal consistency (XOR Table 2 == bitwise XOR under A=00,T=01,C=10,G=11; all 8 rules respect Watson-Crick complementarity). The complement rule statement is directly supported by the paper's text on page 7.

Lower / convention-based confidence for addition_table and subtraction_table: these tables are NOT in this paper. s44147-023-00228-2 supplies only encoding (Table 1) and DNA-XOR (Table 2); its proposed 2DNALM algorithm uses XOR only. DNA addition/subtraction are mentioned solely in the related-work prose (ref [13]). The addition/subtraction tables provided here are the STANDARD chaos-DNA-literature convention (mod-4 arithmetic under A=0,T=1,C=2,G=3, the same algebra as Table 2's XOR), chosen so that add and sub are exact inverses and the encode->op->inverse-op->decode pipeline is provably lossless. If a downstream requirement must match a specific cited paper's add/sub table, that paper should be consulted, but the convention given here is the most widely used and is self-consistent with this paper's XOR table.
