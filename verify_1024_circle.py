"""Verify the odd one out: the 1024 px icon has circular corners, not the squircle."""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def alpha_of(p):
    raw = open(p, "rb").read()
    im = Image.open(io.BytesIO(payload(raw)) if raw[:8] == SIG else io.BytesIO(raw))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


def contour_top(a, size):
    h = size // 2
    out = np.full(h, np.nan)
    for y in range(h):
        idx = np.nonzero(a[y, :] >= 127.5)[0]
        if not len(idx):
            continue
        j = int(idx[0])
        out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (127.5 - a[y, j - 1]) / (a[y, j] - a[y, j - 1])
    return out


a = alpha_of("icon-check/shared/oneoneone-app-icon-1024.png")
size = a.shape[0]
xb = contour_top(a, size)
ok = ~np.isnan(xb)
y = np.arange(size // 2) + 0.5
half = size / 2.0


def circ(r):
    inner = np.clip(r - y, 0.0, r)
    return np.where(y < r, r - np.sqrt(np.maximum(r * r - inner * inner, 0.0)), 0.0)


def se(A, n):
    t = np.clip(1.0 - (np.abs(y - half) / A) ** n, 0.0, None)
    return np.where(np.abs(y - half) < A, half - A * t ** (1.0 / n), 0.0)


best = None
for r in np.arange(0.18 * size, 0.30 * size, 0.02):
    s = float(np.sqrt(((circ(r)[ok] - xb[ok]) ** 2).mean()))
    if best is None or s < best[0]:
        best = (s, r)
for r in np.arange(best[1] - 0.2, best[1] + 0.21, 0.01):
    s = float(np.sqrt(((circ(r)[ok] - xb[ok]) ** 2).mean()))
    if s < best[0]:
        best = (s, r)
print("oneoneone-app-icon-1024.png  %dx%d" % (size, size))
print("  circular corner: r = %.2f px = %.2f %% of the side, RMS %.3f px, max %.1f px"
      % (best[1], 100 * best[1] / size, best[0], np.nanmax(np.abs(circ(best[1]) - xb))))

bs = None
for n in np.arange(3.0, 7.01, 0.05):
    for A in np.arange(0.95 * half, 1.10 * half, 0.0025 * half):
        s = float(np.sqrt(((se(A, n)[ok] - xb[ok]) ** 2).mean()))
        if bs is None or s < bs[0]:
            bs = (s, A, n)
print("  best superellipse: n = %.2f, A = %.2f px (%.1f %% of the half-side), RMS %.2f px"
      % (bs[2], bs[1], 100 * bs[1] / half, bs[0]))
print("  => %.0fx worse than a circular corner: this file is a plain rounded rectangle."
      % (bs[0] / best[0]))

# where the two families differ, row by row
print("\n  row   measured   circle r=%.1f   superellipse n=%.2f" % (best[1], bs[2]))
for row in (0, 1, 2, 4, 8, 16, 32, 64, 128, 200):
    print("  %4d  %8.2f   %10.2f   %16.2f"
          % (row, xb[row], circ(best[1])[row], se(bs[1], bs[2])[row]))

# how many partial-alpha levels -> renderer precision
vals, counts = np.unique(a, return_counts=True)
print("\n  alpha levels: %d distinct, %d strictly partial, %d occurring once, range %d..%d"
      % (len(vals), int(((vals > 0) & (vals < 255)).sum()), int((counts == 1).sum()),
         vals[vals > 0].min(), vals[vals < 255].max()))
corners = [a[0, 0], a[0, -1], a[-1, 0], a[-1, -1]]
print("  corner alpha: %s ; edge means L %.1f R %.1f T %.1f B %.1f"
      % ([int(c) for c in corners], a[:, 0].mean(), a[:, -1].mean(), a[0, :].mean(), a[-1, :].mean()))
