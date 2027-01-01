"""Does resampling turn Apple's n = 5 squircle into the observed n = 4.2? No.
Plus: the mask carried by every icon file, and what that proves about the renderer.
"""

import hashlib
import io
import os

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
S, H = 450, 225


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def alpha_of(p):
    raw = open(p, "rb").read()
    im = Image.open(io.BytesIO(payload(raw)) if raw[:8] == SIG else io.BytesIO(raw))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


# ---------- 1. every icon file, grouped by its alpha mask ----------
print("=== alpha mask of every icon file under icon-check ===")
groups = {}
found = 0
for root, _dirs, files in os.walk("icon-check"):
    for f in sorted(files):
        p = os.path.join(root, f)
        if not f.lower().endswith((".png", ".jpg", ".jpeg")):
            continue
        try:
            a = alpha_of(p)
        except Exception:
            continue
        found += 1
        dig = hashlib.sha256(a.astype(np.uint8).tobytes()).hexdigest()[:12]
        groups.setdefault((a.shape, dig), []).append(p)
for (shape, dig), files in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    print("  %sx%s  mask %s  %2d files: %s"
          % (shape[0], shape[1], dig, len(files),
             ", ".join(os.path.basename(x) for x in files[:4]) + (" ..." if len(files) > 4 else "")))
print("  %d files, %d distinct alpha masks" % (found, len(groups)))

big = [sorted(v) for (sh, _d), v in groups.items() if sh == (S, S)]
if big:
    src = max(big, key=len)[0]
    obs = alpha_of(src)
    print("\n  reference for the fits: %s" % src)
else:
    obs = alpha_of("icon-check/shared/image-2")
    print("\n  reference for the fits: icon-check/shared/image-2")

vals, counts = np.unique(obs, return_counts=True)
print("  alpha levels strictly between 0 and 255: %d ; occurring exactly once: %d ; range %d..%d"
      % (int(((vals > 0) & (vals < 255)).sum()), int((counts == 1).sum()),
         vals[vals > 0].min(), vals[vals < 255].max()))

# ---------- 2. fits ----------
def contour(A, th=127.5, n=H):
    out = np.full(n, np.nan)
    for y in range(n):
        idx = np.nonzero(A[y, :S] >= th)[0]
        if not len(idx):
            continue
        j = int(idx[0])
        if j == 0:
            out[y] = 0.0
        else:
            lo, hi = A[y, j - 1], A[y, j]
            out[y] = (j - 1) + 0.5 + (0.0 if hi == lo else (th - lo) / (hi - lo))
    return out


yy = np.arange(H) + 0.5
Y = yy - S / 2.0


def se_edge(A, n):
    t = np.clip(1.0 - (np.abs(Y) / A) ** n, 0.0, None)
    return np.where(np.abs(Y) < A, S / 2.0 - A * t ** (1.0 / n), 0.0)


def fit(xb, nlo=3.0, nhi=6.5):
    ok = ~np.isnan(xb)
    b = None
    for n in np.arange(nlo, nhi + 1e-9, 0.02):
        for A in np.arange(218.0, 234.01, 0.25):
            d = se_edge(A, n)[ok] - xb[ok]
            s = float(np.sqrt((d * d).mean()))
            if b is None or s < b[0]:
                b = (s, (A, n))
    for n in np.arange(b[1][1] - 0.1, b[1][1] + 0.101, 0.005):
        for A in np.arange(b[1][0] - 0.5, b[1][0] + 0.51, 0.05):
            d = se_edge(A, n)[ok] - xb[ok]
            s = float(np.sqrt((d * d).mean()))
            if s < b[0]:
                b = (s, (A, n))
    return b


def render(n, A, size=1024, ss=4):
    A = float(A)
    g = (np.arange(size * ss) + 0.5) / ss
    half = size / 2.0
    dxn = (np.abs(g - half) / A) ** n
    out = np.empty((size, size), np.float32)
    step = max(1, (1 << 21) // (size * ss))
    for y0 in range(0, size, step):
        y1 = min(size, y0 + step)
        yy2 = g[y0 * ss : y1 * ss][:, None]
        inside = ((np.abs(yy2 - half) / A) ** n + dxn[None, :]) <= 1.0
        out[y0:y1] = inside.astype(np.float32).reshape(y1 - y0, ss, size, ss).mean(axis=(1, 3))
    return out * 255.0


def down(m, size=S, meth=Image.LANCZOS):
    return np.asarray(Image.fromarray(np.clip(m, 0, 255).astype(np.uint8))
                      .resize((size, size), meth)).astype(np.float64)


print("\n=== does resampling shrink the exponent? ===")
print("  %-42s refit n    A     RMS      circle r" % "source")
for lbl, m in (
    ("true n = 5.0 inscribed, 1024 -> 450 LANCZOS", down(render(5.0, 512.0))),
    ("true n = 5.0 inscribed, 1600 -> 450 BICUBIC", down(render(5.0, 800.0, 1600), meth=Image.BICUBIC)),
    ("true n = 5.0 inscribed, direct 450, 4x4 SS", render(5.0, 225.0, S, 4)),
    ("true n = 5.0, A = 1.004 (overfull), 1024 -> 450", down(render(5.0, 514.05))),
    ("true n = 4.2, A = 1.005, direct 450, 4x4 SS", render(4.2, 226.1, S, 4)),
    ("OBSERVED FILE", obs),
):
    b = fit(contour(m))
    print("  %-42s %6.2f %6.1f  %5.2f" % (lbl, b[1][1], b[1][0], b[0]))

print("\n=== the (n, A) ridge on the observed mask ===")
xb = contour(obs)
ok = ~np.isnan(xb)
for n in (3.8, 4.0, 4.2, 4.4, 4.6, 5.0):
    best = None
    for A in np.arange(220.0, 234.01, 0.05):
        d = se_edge(A, n)[ok] - xb[ok]
        s = float(np.sqrt((d * d).mean()))
        if best is None or s < best[0]:
            best = (s, A)
    print("  n = %.1f -> A = %.2f px (%.2f %% of the half-side), RMS %.2f px"
          % (n, best[1], 100 * best[1] / (S / 2.0), best[0]))
b = fit(xb)
print("  best overall: n = %.3f, A = %.2f px, RMS %.2f px" % (b[1][1], b[1][0], b[0]))
print("\n  exponent range whose best-case RMS stays within 25 %% of the best:")
lim = b[0] * 1.25
keep = []
for n in np.arange(3.0, 6.51, 0.02):
    best = None
    for A in np.arange(220.0, 234.01, 0.1):
        e = se_edge(A, n)
        s = float(np.sqrt(((e[ok] - xb[ok]) ** 2).mean()))
        if best is None or s < best:
            best = s
    if best <= lim:
        keep.append(n)
if keep:
    print("    n from %.2f to %.2f (best-RMS at the ends %.2f and %.2f px, ceiling %.2f px)"
          % (min(keep), max(keep),
             min((lambda e: float(np.sqrt(((e[ok] - xb[ok]) ** 2).mean())))(se_edge(a, min(keep)))
                 for a in np.arange(220.0, 234.01, 0.5)),
             min((lambda e: float(np.sqrt(((e[ok] - xb[ok]) ** 2).mean())))(se_edge(a, max(keep)))
                 for a in np.arange(220.0, 234.01, 0.5)),
             lim))
