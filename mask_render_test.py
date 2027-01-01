"""Can a single high-precision antialiased render at 450 px explain the mask?

The observed 450 x 450 mask has 237 distinct alpha levels across 2 687 partially
transparent pixels. A box-downscale from a small source cannot produce that many
levels; a Core Graphics style render with fine coverage sampling can.

Render the superellipse directly at 450 px with 16x16 coverage sampling, then:
  - count distinct alpha levels and partial pixels
  - refit the exponent with the same contour fit used on the observed file
  - map the (n, A) ridge to see how exponent and amplitude trade off
"""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
S, H = 450, 225
SS = 16


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def alpha_of(p):
    im = Image.open(io.BytesIO(payload(open(p, "rb").read())))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


obs = alpha_of("icon-check/image-2")


def render(n, A, ss=SS, size=S):
    """|x/A|^n + |y/A|^n <= 1, A in px from the centre, tile of `size` px, ss x ss coverage."""
    A = float(A)
    g = (np.arange(size * ss) + 0.5) / ss            # sample centre in px
    half = size / 2.0
    out = np.empty((size, size), np.float32)
    rows_per = max(1, (1 << 22) // (size * ss))
    for y0 in range(0, size, rows_per):
        y1 = min(size, y0 + rows_per)
        yy = g[y0 * ss : y1 * ss][:, None]
        dy = np.abs(yy - half) / A
        dx = np.abs((g - half)[None, :]) / A
        inside = (dy ** n + dx ** n) <= 1.0
        cov = inside.astype(np.float32).reshape(y1 - y0, ss, size * ss)
        cov = cov.reshape(y1 - y0, ss, size, ss).mean(axis=(1, 3))
        out[y0:y1] = cov * 255.0
    return out.astype(np.float64)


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


def fit(xb):
    ok = ~np.isnan(xb)
    b = None
    for n in np.arange(3.0, 6.51, 0.02):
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


print("observed: %d levels, %d partial px, area %.5f"
      % (len(np.unique(obs)), int(((obs > 0) & (obs < 255)).sum()), obs.sum() / 255 / S / S))

print("\n=== 16x16 coverage render at 450 px ===")
for n, A in ((4.2, 226.1), (4.5, 225.0), (5.0, 225.0), (5.0, 226.1)):
    m = render(n, A)
    d = np.abs(m - obs)
    b = fit(contour(m))
    print("  source n=%.2f A=%.1f : %3d levels, %4d partial, area %.5f | mean|da| %.2f RMS %.2f"
          " | refit n=%.2f A=%.1f RMS %.2f"
          % (n, A, len(np.unique(m)), int(((m > 0) & (m < 255)).sum()),
             m.sum() / 255 / S / S, d.mean(), float(np.sqrt((d * d).mean())),
             b[1][1], b[1][0], b[0]))

print("\n=== the (n, A) ridge: equally good fits ===")
xb = contour(obs)
ok = ~np.isnan(xb)
for n in (4.0, 4.2, 4.5, 5.0, 5.5):
    best = None
    for A in np.arange(222.0, 231.01, 0.05):
        d = se_edge(A, n)[ok] - xb[ok]
        s = float(np.sqrt((d * d).mean()))
        if best is None or s < best[0]:
            best = (s, A)
    print("  n = %.1f  -> best A = %.2f px (%.2f %% of the half-side), RMS %.2f px"
          % (n, best[1], 100 * best[1] / (S / 2.0), best[0]))
print("  => the exponent is weakly constrained once amplitude floats; the shape sits between")
print("     the Lamé quartic (n=4) and Apple's quintic (n=5), nearer the quartic.")
