"""Is the n = 4.2 of the 450 px mask a downscale artefact of Apple's quintic squircle?

Test A - pipeline identification.
  The observed mask has 237 distinct alpha values and 2 687 partial pixels. A mask
  rasterised directly at 450 px with k x k supersampling can only produce k^2 + 1
  distinct levels, so the file has been resampled. Rebuild candidate pipelines and
  compare: distinct alpha levels, partial-pixel count, and the alpha histogram.

Test B - does downscaling shrink the fitted exponent?
  Rasterise the squircle family at 1024 px, resample to 450, then run the same
  contour fit that gave n = 4.20 on the observed file. If a true n = 5 (Apple's
  published quintic) comes out as ~4.2 after the resample, then the observed
  450 px mask is consistent with Apple's shape and the low exponent is an artefact.
"""

import io
from math import gamma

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
print("observed 450 mask: %d distinct alpha levels, %d partial px, area %.5f"
      % (len(np.unique(obs)), int(((obs > 0) & (obs < 255)).sum()),
         obs.sum() / 255.0 / (S * S)))


def levels(a):
    return len(np.unique(a))


def partial(a):
    return int(((a > 0) & (a < 255)).sum())


# ---------------- Test A: which pipeline explains the alpha statistics? ----------------
def superellipse_mask(n, A_frac, size, ss=4):
    """|x/A|^n + |y/A|^n <= 1 with A = A_frac * half-size, clipped to the tile."""
    A = A_frac * size / 2.0
    g = (np.arange(size * ss) + 0.5) / ss - size / 2.0
    U, V = np.meshgrid(g, g)
    inside = (np.abs(U / A) ** n + np.abs(V / A) ** n) <= 1.0
    return (inside.astype(np.float32).reshape(size, ss, size, ss).mean(axis=(1, 3)) * 255.0)


def rr_mask(frac, size, ss=4):
    from PIL import ImageDraw
    m = Image.new("L", (size * ss, size * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, size * ss - 1, size * ss - 1],
                                        radius=int(round(frac * size * ss)), fill=255)
    return np.asarray(m.resize((size, size), Image.LANCZOS)).astype(np.float64)


def resample(m, size, method):
    return np.asarray(Image.fromarray(np.clip(m, 0, 255).astype(np.uint8))
                      .resize((size, size), method)).astype(np.float64)


METHODS = {"LANCZOS": Image.LANCZOS, "BICUBIC": Image.BICUBIC, "BILINEAR": Image.BILINEAR}
print("\n=== Test A: alpha statistics of candidate pipelines ===")
cands = []
for n, A, lbl in ((5.0, 1.0, "n5 inscribed"), (4.2, 1.005, "n4.2 A1.005")):
    for src in (900, 1024, 1200):
        m0 = superellipse_mask(n, A, src, ss=2)
        for mname, meth in METHODS.items():
            m = resample(m0, S, meth)
            cands.append((("%s  raster %d -> 450 %s" % (lbl, src, mname)), m))
m0 = superellipse_mask(4.2, 1.005, S, ss=8)
cands.append(("n4.2 A1.005  direct 450, 8x8 SS", m0))
m0 = superellipse_mask(4.2, 1.005, S, ss=4)
cands.append(("n4.2 A1.005  direct 450, 4x4 SS", m0))
cands.append(("rounded rect 26.6 % direct 450", rr_mask(0.266, S)))

print("  %-40s levels  partial   mean|da|   RMS" % "pipeline")
rowsA = []
for lbl, m in cands:
    d = np.abs(m - obs)
    rowsA.append((float(np.sqrt((d * d).mean())), lbl, levels(m), partial(m), d.mean()))
for rms, lbl, lv, pv, md in sorted(rowsA):
    print("  %-40s %6d %8d   %6.2f  %6.2f" % (lbl, lv, pv, md, rms))
print("  %-40s %6d %8d" % ("OBSERVED", levels(obs), partial(obs)))


# ---------------- Test B: fit exponent after each resample ---------------------------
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


def rr_edge(r):
    inner = np.clip(r - yy, 0.0, r)
    return np.where(yy < r, r - np.sqrt(np.maximum(r * r - inner * inner, 0.0)), 0.0)


def fit_squircle(xb):
    ok = ~np.isnan(xb)
    b = None
    for n in np.arange(2.0, 9.01, 0.02):
        for A in np.arange(218.0, 236.01, 0.25):
            e = se_edge(A, n)
            d = e[ok] - xb[ok]
            s = float(np.sqrt((d * d).mean()))
            if b is None or s < b[0]:
                b = (s, (A, n))
    for n in np.arange(b[1][1] - 0.1, b[1][1] + 0.101, 0.005):
        for A in np.arange(b[1][0] - 0.6, b[1][0] + 0.61, 0.05):
            e = se_edge(A, n)
            d = e[ok] - xb[ok]
            s = float(np.sqrt((d * d).mean()))
            if s < b[0]:
                b = (s, (A, n))
    return b


def fit_circle(xb):
    ok = ~np.isnan(xb)
    b = None
    for r in np.arange(60.0, 180.0, 0.05):
        e = rr_edge(r)
        d = e[ok] - xb[ok]
        s = float(np.sqrt((d * d).mean()))
        if b is None or s < b[0]:
            b = (s, r)
    return b


print("\n=== Test B: exponent recovered after rasterise-and-downscale ===")
print("  %-34s fitted n     A      RMS     circle r / RMS" % "source")
for lbl, m in (("true n = 5.0, inscribed, 1024->LANCZOS", resample(superellipse_mask(5.0, 1.0, 1024, 2), S, Image.LANCZOS)),
               ("true n = 5.0, inscribed, 1200->LANCZOS", resample(superellipse_mask(5.0, 1.0, 1200, 2), S, Image.LANCZOS)),
               ("true n = 5.0, inscribed, direct 450 4x4", superellipse_mask(5.0, 1.0, S, 4)),
               ("true n = 5.0, A=1.02, 1024->LANCZOS", resample(superellipse_mask(5.0, 1.02, 1024, 2), S, Image.LANCZOS)),
               ("true n = 4.2, A=1.005, direct 450 8x8", superellipse_mask(4.2, 1.005, S, 8)),
               ("OBSERVED FILE", obs)):
    xb = contour(m)
    sn, sp = fit_squircle(xb)
    sc, sr = fit_circle(xb)
    print("  %-34s %5.2f  %6.1f  %5.2f     %5.1f / %5.2f"
          % (lbl, sp[1], sp[0], sn, sr, sc))

print("\n=== area after downscale ===")
for lbl, m in (("true n=5 inscribed 1024->LANCZOS", resample(superellipse_mask(5.0, 1.0, 1024, 2), S, Image.LANCZOS)),
               ("true n=5 inscribed, analytic at 450", superellipse_mask(5.0, 1.0, S, 8)),
               ("OBSERVED", obs)):
    print("  %-36s %.5f" % (lbl, m.sum() / 255.0 / (S * S)))
