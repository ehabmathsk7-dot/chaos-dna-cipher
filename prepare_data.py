"""
prepare_data.py — Phase 0 data preparation utility.

Builds the test-image corpus used throughout the paper:
  data/standard/  : grayscale standard images at 256x256 and 512x512
  data/special/   : all-zero and all-255 images at 256x256 and 512x512
                    (REQUIRED to demonstrate CPA resistance)

Standard images are sourced from the reference repos under data/_extracted/.
Baboon / Cameraman are noted if missing (download from USC-SIPI later).
"""
import os
import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
EXTRACTED = os.path.join(ROOT, "data", "_extracted")
STD_DIR = os.path.join(ROOT, "data", "standard")
SPC_DIR = os.path.join(ROOT, "data", "special")
os.makedirs(STD_DIR, exist_ok=True)
os.makedirs(SPC_DIR, exist_ok=True)

SIZES = [256, 512]

# name -> source path (relative to EXTRACTED). Missing ones are reported.
STANDARD_SOURCES = {
    "lena": os.path.join(
        EXTRACTED, "image-encryption-scheme-master",
        "image-encryption-scheme-master", "images", "Lenna.png"),
    "peppers": os.path.join(
        EXTRACTED, "Image-encryption-in-chaos.-master",
        "Image-encryption-in-chaos.-master", "images", "peppers.png"),
    # baboon: 512x512 grayscale fetched from Burkardt's standard test-image set.
    "baboon": os.path.join(STD_DIR, "_sources", "baboon_src.png"),
    # cameraman: handled separately below (from skimage.data.camera()).
}


def save_gray(arr, path):
    Image.fromarray(arr.astype(np.uint8), mode="L").save(path)


def prepare_standard():
    made, missing = [], []
    for name, src in STANDARD_SOURCES.items():
        if not os.path.isfile(src):
            missing.append(name)
            continue
        img = Image.open(src).convert("L")
        for s in SIZES:
            out = os.path.join(STD_DIR, f"{name}_{s}.png")
            img.resize((s, s), Image.BICUBIC).save(out)
            made.append(out)
    # cameraman from skimage (offline, standard 512x512 grayscale)
    cam_src = os.path.join(STD_DIR, "_sources", "cameraman_src.npy")
    try:
        if os.path.isfile(cam_src):
            cam = Image.fromarray(np.load(cam_src).astype(np.uint8), mode="L")
        else:
            import skimage.data as skd
            cam = Image.fromarray(skd.camera().astype(np.uint8), mode="L")
        for s in SIZES:
            out = os.path.join(STD_DIR, f"cameraman_{s}.png")
            cam.resize((s, s), Image.BICUBIC).save(out)
            made.append(out)
    except Exception as e:  # pragma: no cover
        missing.append(f"cameraman ({e})")
    return made, missing


def prepare_special():
    made = []
    for s in SIZES:
        z = np.zeros((s, s), dtype=np.uint8)
        o = np.full((s, s), 255, dtype=np.uint8)
        pz = os.path.join(SPC_DIR, f"allzero_{s}.png")
        po = os.path.join(SPC_DIR, f"all255_{s}.png")
        save_gray(z, pz)
        save_gray(o, po)
        made += [pz, po]
    return made


if __name__ == "__main__":
    std, missing = prepare_standard()
    spc = prepare_special()
    print("STANDARD created:")
    for p in std:
        print("  ", os.path.relpath(p, ROOT))
    print("SPECIAL created:")
    for p in spc:
        print("  ", os.path.relpath(p, ROOT))
    if missing:
        print("MISSING standard images (download from USC-SIPI):", ", ".join(missing))
