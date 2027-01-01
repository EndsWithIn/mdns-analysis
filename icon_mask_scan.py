"""Apply the squircle fit (exponent n, amplitude A) to every masked icon in the run.

Goal: which files carry the same render signature as the 450 px mask?
For each image with alpha: mask hash, area fraction, best-fit n and A, best circle r,
how overfull the curve is (A / half-side), and whether a resample of the 450 mask
explains it.
"""

import hashlib
import io
import os

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def load_alpha(p):
    raw = open(p, "rb").read()
    im = Image.open(io.BytesIO(payload(raw)) if raw[:8] == SIG else io.BytesIO(raw))
    im.load()
    a = np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)
    return a, im.size


def contour_top(a, size):
    """left-edge 50 % crossing, sub-pixel, over the top half of the tile"""
    h = size // 2
    out = np.full(h, np.nan)
    for y in range(h):
        idx = np.nonzero(a[y, :] >= 127.5)[0]
        if not len(idx):
            continue
        j = int(idx[0])
        if j == 0:
            out[y] = 0.0
        else:
            lo, hi = a[y, j - 1], a[y, j]
            out[y] = (j - 1) + 0.5 + (0.0 if hi == lo else (127.5 - lo) / (hi - lo))
    return out


def make_models(size):
    h = size // 2
    dy = (np.arange(h) + 0.5) - size / 2.0
    half = size / 2.0

    def se(A, n):
        t = np.clip(1.0 - (np.abs(dy) / A) ** n, 0.0, None)
        return np.where(np.abs(dy) < A, half - A * t ** (1.0 / n), 0.0)

    def circ(r):
        inner = np.clip(r - (np.arange(h) + 0.5), 0.0, r)
        return np.where(np.arange(h) + 0.5 < r,
                        r - np.sqrt(np.maximum(r * r - inner * inner, 0.0)), 0.0)

    return se, circ, half


def fits(xb, size):
    ok = ~np.isnan(xb)
    se, circ, half = make_models(size)
    if ok.sum() < 20:
        return None
    b = None
    for n in np.arange(3.0, 6.01, 0.05):
        for A in np.arange(0.93 * half, 1.045 * half, 0.005 * half):
            e = se(A, n)
            s = float(np.sqrt(((e[ok] - xb[ok]) ** 2).mean()))
            if b is None or s < b[0]:
                b = (s, A, n)
    for n in np.arange(b[2] - 0.12, b[2] + 0.121, 0.01):
        for A in np.arange(b[1] - 0.01 * half, b[1] + 0.0101 * half, 0.001 * half):
            e = se(A, n)
            s = float(np.sqrt(((e[ok] - xb[ok]) ** 2).mean()))
            if s < b[0]:
                b = (s, A, n)
    bc = None
    for r in np.arange(0.15 * size, 0.42 * size, 0.001 * size):
        e = circ(r)
        s = float(np.sqrt(((e[ok] - xb[ok]) ** 2).mean()))
        if bc is None or s < bc[0]:
            bc = (s, r)
    return b, bc, half


paths = []
for root, _d, files in os.walk("icon-check"):
    for f in sorted(files):
        if f.lower().endswith((".png", ".jpg", ".jpeg")):
            paths.append(os.path.join(root, f))

rows = []
for p in paths:
    try:
        a, (w, h) = load_alpha(p)
    except Exception as e:
        print("%-58s could not load (%s)" % (p, type(e).__name__))
        continue
    mask_hash = hashlib.sha256(a.astype(np.uint8).tobytes()).hexdigest()[:10]
    area = a.sum() / 255.0 / (w * h)
    info = {"p": p, "size": (w, h), "hash": mask_hash, "area": area,
            "amin": int(a.min()), "amax": int(a.max()),
            "partial": int(((a > 0) & (a < 255)).sum()),
            "levels": int(len(np.unique(a))), "a": a}
    if w == h:
        r = fits(contour_top(a, w), w)
        if r:
            b, bc, half = r
            info.update(n=b[2], A=b[1], elem_rms=b[0], circ_r=bc[1], circ_rms=bc[0],
                        frac=b[1] / half, half=half)
    rows.append(info)

print("%-52s %9s %8s %7s %6s %5s %6s %6s"
      % ("file", "mask", "area", "levels", "n", "A/half", "circ r", "RMS c/se"))
for i in sorted(rows, key=lambda r: (r["hash"], str(r["p"]))):
    if "n" in i:
        print("%-52s %9s %8.4f %7d %6.2f %6.3f %6.1f %5.2f/%4.2f"
              % (os.path.relpath(i["p"]), i["hash"], i["area"], i["levels"],
                 i["n"], i["frac"], i["circ_r"], i["circ_rms"], i["elem_rms"]))
    else:
        print("%-52s %9s %8.4f %7d  (unmasked or not square: alpha %d..%d)"
              % (os.path.relpath(i["p"]), i["hash"], i["area"], i["levels"], i["amin"], i["amax"]))

print("\n=== group by mask hash ===")
g = {}
for i in rows:
    g.setdefault(i["hash"], []).append(i)
for hh, items in sorted(g.items(), key=lambda kv: -len(kv[1])):
    sz = sorted({i["size"] for i in items})
    print("  %s  %2d files  sizes %s  %s" % (hh, len(items), sz,
          "; ".join(os.path.basename(i["p"]) for i in items)))

print("\n=== is any 1024 mask the 450 mask resampled? ===")
ref = [i for i in rows if i["size"] == (450, 450)]
if ref:
    a450 = ref[0]["a"]
    for i in rows:
        if i["size"] == (450, 450):
            continue
        if i["size"][0] != i["size"][1]:
            continue
        up = np.asarray(Image.fromarray(np.clip(a450, 0, 255).astype(np.uint8))
                        .resize(i["size"], Image.LANCZOS)).astype(np.float64)
        d = np.abs(up - i["a"])
        down = np.asarray(Image.fromarray(np.clip(i["a"], 0, 255).astype(np.uint8))
                          .resize((450, 450), Image.LANCZOS)).astype(np.float64)
        d2 = np.abs(down - a450)
        print("  %-44s 450->%d up: mean|da| %6.2f | %d->450 down: mean|da| %6.2f"
              % (os.path.basename(i["p"]), i["size"][0], d.mean(),
                 i["size"][0], d2.mean()))
