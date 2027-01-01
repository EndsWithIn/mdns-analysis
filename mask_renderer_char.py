"""Characterise the mask renderer: alpha histogram, and a cheap full-mask fit."""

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
    im = Image.open(io.BytesIO(payload(open(p, "rb").read())))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


obs = alpha_of("icon-check/image-2")
vals, counts = np.unique(obs, return_counts=True)
print("alpha histogram: %d levels strictly between 0 and 255" % int(((vals > 0) & (vals < 255)).sum()))
for i in np.argsort(counts)[::-1][:8]:
    print("   alpha %3d  x %d" % (vals[i], counts[i]))
print("   levels occurring exactly once: %d" % int((counts == 1).sum()))
print("   max below 255: %d ; min above 0: %d" % (vals[vals < 255].max(), vals[vals > 0].min()))

# --- cheap analytic coverage: exact area of the superellipse inside each pixel -------
yy = np.arange(S) + 0.5
Y = yy - S / 2.0
xs = np.arange(S)


def model(n, A, ssy=8):
    """per-row boundary x, sub-sampled 8 times vertically, exact horizontal coverage"""
    sub = (np.arange(S * ssy) + 0.5) / ssy
    dy = np.abs(sub - S / 2.0) / A
    t = np.clip(1.0 - dy ** n, 0.0, None)
    half = A * t ** (1.0 / n)
    edge = (S / 2.0 - half)[:, None]
    cov = np.clip(edge - xs[None, :] + 1.0, 0.0, 1.0)       # left side coverage
    cov = 1.0 - cov                                          # inside right of the edge
    cov = cov.reshape(S, ssy, S).mean(axis=1)
    return cov * 255.0


def model_sym(n, A, ssy=8):
    """symmetric version: coverage = area inside the tile minus the two outside corners"""
    sub = (np.arange(S * ssy) + 0.5) / ssy
    dy = np.abs(sub - S / 2.0) / A
    t = np.clip(1.0 - dy ** n, 0.0, None)
    half = A * t ** (1.0 / n)
    x = xs + 0.5
    d = np.abs(x - S / 2.0)
    out = np.clip(d[None, :] - (half[:, None]), 0.0, 1.0)
    cov = 1.0 - out
    return cov.reshape(S, ssy, S).mean(axis=1) * 255.0


print("\n=== full-mask fit, 8 sub-rows per row, exact horizontal coverage ===")
best = None
for n in np.arange(3.4, 5.41, 0.05):
    for A in np.arange(222.0, 230.01, 0.25):
        m = model_sym(n, A)
        s = float(np.sqrt(((m - obs) ** 2).mean()))
        if best is None or s < best[0]:
            best = (s, (A, n))
print("  coarse: n = %.2f A = %.1f  RMS %.2f" % (best[1][1], best[1][0], best[0]))
b2 = best
for n in np.arange(best[1][1] - 0.15, best[1][1] + 0.151, 0.02):
    for A in np.arange(best[1][0] - 0.8, best[1][0] + 0.81, 0.1):
        m = model_sym(n, A)
        s = float(np.sqrt(((m - obs) ** 2).mean()))
        if s < b2[0]:
            b2 = (s, (A, n))
m = model_sym(*b2[1])
d = np.abs(m - obs)
print("  refined: n = %.2f A = %.2f px  RMS %.2f  mean|da| %.2f  px>16 %d  px>64 %d"
      % (b2[1][1], b2[1][0], b2[0], d.mean(), int((d > 16).sum()), int((d > 64).sum())))
print("  area: model %.5f vs observed %.5f" % (m.sum() / 255 / S / S, obs.sum() / 255 / S / S))

print("\n=== do the icon files share this alpha mask exactly? ===")
d0 = "icon-check"
groups = {}
if os.path.isdir(d0):
    for f in sorted(os.listdir(d0)):
        p = os.path.join(d0, f)
        if os.path.isfile(p) and f.lower().endswith((".png", ".jpg", ".jpeg")):
            try:
                a = alpha_of(p)
            except Exception:
                continue
            if a.shape == (S, S):
                dig = hashlib.sha256(a.astype(np.uint8).tobytes()).hexdigest()[:12]
                groups.setdefault(dig, []).append(f)
for dig, files in sorted(groups.items(), key=lambda kv: -len(kv[1])):
    print("  %s : %2d files  %s" % (dig, len(files), ", ".join(files[:5]) + (" ..." if len(files) > 5 else "")))
print("  %d distinct masks across %d files" % (len(groups), sum(len(v) for v in groups.values())))
