"""Squircle or plain rounded rectangle? Final fit on the shared 450 px icon mask.

Reference: the alpha mask carried byte-identically by all 13 of the 450 x 450 icons
(`icon-check/image-2` is one).  The contour used is the 50 % alpha crossing, taken at
the pixel-row centre (y + 0.5), with the same convention applied to every model.
"""

import io
from math import gamma

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"
S = 450
H = S // 2


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def alpha_of(path):
    im = Image.open(io.BytesIO(payload(open(path, "rb").read())))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


a = alpha_of("icon-check/image-2")
assert a.shape == (S, S)


def contour(A, th=127.5, n=H):
    out = np.full(n, np.nan)
    for y in range(n):
        line = A[y, :S]
        idx = np.nonzero(line >= th)[0]
        if not len(idx):
            continue
        j = int(idx[0])
        if j == 0:
            out[y] = 0.0
        else:
            a0, a1 = line[j - 1], line[j]
            out[y] = (j - 1) + 0.5 + (0.0 if a1 == a0 else (th - a0) / (a1 - a0))
    return out


xb = contour(a)
ok = ~np.isnan(xb)
yy = np.arange(H, dtype=float) + 0.5           # pixel-row centres, px from the top edge
Y = yy - S / 2.0

print("mask %dx%d   area %.5f   partial-alpha px %d   contour pts %d"
      % (S, S, a.sum() / 255.0 / (S * S), int(((a > 0) & (a < 255)).sum()), ok.sum()))

# ---- Test 1: flat run vs corner depth, the contradiction for any circular corner ----
r0 = contour(a, n=1)[0]
flat50 = None
line = a[0]
idx = np.nonzero(line >= 127.5)[0]
flat50 = (idx[0], idx[-1])
corner_depth = int(np.nonzero((xb <= 0.5) & ok)[0][0])
print("\n=== Test 1: can a circular-corner rectangle explain the silhouette? ===")
print("  row 0, 50 %% alpha span           : %d .. %d   (flat run %d px)"
      % (flat50[0], flat50[1], flat50[1] - flat50[0] + 1))
print("  a circle needs r = (S - flat)/2   : %.1f px  (%.1f %% of the side)"
      % ((S - (flat50[1] - flat50[0] + 1)) / 2.0, 100 * (S - (flat50[1] - flat50[0] + 1)) / 2.0 / S))
print("  the corner reaches the left edge at row %d  ->  a circle needs r = %d px (%.1f %%)"
      % (corner_depth, corner_depth, 100 * corner_depth / S))
print("  disagreement: %.1f px - the flat run and the corner depth are consistent, so a"
      % abs((S - (flat50[1] - flat50[0] + 1)) / 2.0 - corner_depth))
print("  circular corner of radius ~%.1f px (%.1f %%) is allowed by these two numbers; the"
      % ((S - (flat50[1] - flat50[0] + 1)) / 2.0, 100 * (S - (flat50[1] - flat50[0] + 1)) / 2.0 / S))
print("  question is whether a circular arc also follows the contour between them (Test 2).")


def rr_edge(r):
    inner = np.clip(r - yy, 0.0, r)
    return np.where(yy < r, r - np.sqrt(np.maximum(r * r - inner * inner, 0.0)), 0.0)


def se_edge(A, n):
    t = np.clip(1.0 - (np.abs(Y) / A) ** n, 0.0, None)
    return np.where(np.abs(Y) < A, S / 2.0 - A * t ** (1.0 / n), 0.0)


def rms(e):
    d = e[ok] - xb[ok]
    return float(np.sqrt((d * d).mean())), float(np.abs(d).max())


def best(fn, grid):
    b = None
    for p in grid:
        e = fn(*p) if isinstance(p, tuple) else fn(p)
        s = rms(e)
        if b is None or s[0] < b[0][0]:
            b = (s, p, e)
    return b


print("\n=== Test 2: least-squares fits to the corner contour (%d rows) ===" % ok.sum())
rows = {}
rows["circle-corner rect, r = 32.0 %% (generic, 144 px)"] = (rms(rr_edge(0.32 * S)), rr_edge(0.32 * S))
rows["circle-corner rect, r = 35.4 %% (159 px, flat-run match)"] = (rms(rr_edge(159.5)), rr_edge(159.5))
bRR = best(rr_edge, [(r,) for r in np.arange(20.0, 224.0, 0.05)])
rows["circle-corner rect, best r = %.1f px (%.1f %%)" % (bRR[1][0], 100 * bRR[1][0] / S)] = (bRR[0], bRR[2])

for n in (2.0, 4.0, 5.0):
    e = se_edge(S / 2.0, n)
    rows["superellipse n = %.0f, inscribed" % n] = (rms(e), e)
    b = best(lambda A: se_edge(A, n), [(A,) for A in np.arange(220.0, 245.01, 0.25)])
    rows["superellipse n = %.0f, best A = %.1f px" % (n, b[1][0])] = (b[0], b[2])

bSE = best(se_edge, [(A, n) for n in np.arange(2.0, 10.01, 0.05) for A in np.arange(222.0, 240.01, 0.5)])
for n in np.arange(bSE[1][1] - 0.3, bSE[1][1] + 0.31, 0.01):
    for A in np.arange(bSE[1][0] - 1.0, bSE[1][0] + 1.01, 0.1):
        e = se_edge(A, n)
        s = rms(e)
        if s[0] < bSE[0][0]:
            bSE = (s, (A, n), e)
A_best, n_best = bSE[1]
rows["superellipse, best n = %.2f, A = %.1f px" % (n_best, A_best)] = (bSE[0], bSE[2])

for lbl, (s, _e) in sorted(rows.items(), key=lambda kv: kv[1][0][0]):
    print("  %-56s RMS %5.2f px   max %5.1f px" % (lbl, s[0], s[1]))

print("\n  circle family best   : RMS %.2f px" % bRR[0][0])
print("  squircle family best : RMS %.2f px  (n = %.2f, amplitude %.1f %% of the half-side)"
      % (bSE[0][0], n_best, 100 * A_best / (S / 2.0)))


def rr_mask(r, n=S, ss=4):
    m = Image.new("L", (n * ss, n * ss), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, n * ss - 1, n * ss - 1],
                                        radius=int(round(r * ss)), fill=255)
    return np.asarray(m.resize((n, n), Image.LANCZOS)).astype(np.float32)


def se_mask(A, nn, n=S, ss=2):
    g = (np.arange(n * ss) + 0.5) / ss - n / 2.0
    U, V = np.meshgrid(g, g)
    inside = (np.abs(U / A) ** nn + np.abs(V / A) ** nn) <= 1.0
    return inside.astype(np.float32).reshape(n, ss, n, ss).mean(axis=(1, 3)) * 255.0


print("\n=== whole-mask agreement (all 450x450 px) ===")
for lbl, m in (
    ("superellipse n = %.2f, A = %.1f" % (n_best, A_best), se_mask(A_best, n_best)),
    ("superellipse n = 5, inscribed", se_mask(S / 2.0, 5.0)),
    ("circle-corner rect best r = %.1f px" % bRR[1][0], rr_mask(bRR[1][0])),
    ("circle-corner rect r = 32 %%", rr_mask(0.32 * S)),
):
    d = np.abs(m - a)
    print("  %-42s mean|da| %5.2f  RMS %5.2f  px>16 %5d  px>64 %5d"
          % (lbl, d.mean(), float(np.sqrt((d * d).mean())), int((d > 16).sum()), int((d > 64).sum())))

print("\n=== area cross-check (analytic) ===")


def se_area(A, n):
    return 4 * A * A * gamma(1 + 1.0 / n) ** 2 / gamma(1 + 2.0 / n) / (S * S)


print("  observed                        %.5f" % (a.sum() / 255.0 / (S * S)))
for lbl, A, n in (("superellipse n=4", S / 2.0, 4.0), ("superellipse n=5", S / 2.0, 5.0),
                  ("superellipse fitted", A_best, n_best)):
    print("  %-30s %.5f" % (lbl, min(1.0, se_area(A, n))))
for f in (0.2237, bRR[1][0] / S, 0.32):
    print("  circle-corner rect r=%.4f S     %.5f" % (f, 1 - (4 - np.pi) * f * f))

print("\n=== contour table ===")
print("  row :  observed   best circle   best squircle")
for y in (0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128):
    print("  %3d : %9.2f %13.2f %15.2f" % (y, xb[y], bRR[2][y], bSE[2][y]))

# visual
C = 200
panels = [("observed mask", a), ("circle r=%.0f" % bRR[1][0], rr_mask(bRR[1][0])),
          ("circle r=32%", rr_mask(0.32 * S)), ("squircle n=5", se_mask(S / 2.0, 5.0)),
          ("squircle n=%.1f" % n_best, se_mask(A_best, n_best))]
sheet = Image.new("RGB", (C * len(panels) + 8 * (len(panels) - 1), C + 22), (245, 245, 248))
dr = ImageDraw.Draw(sheet)
for i, (lbl, m) in enumerate(panels):
    sheet.paste(Image.fromarray(np.clip(m, 0, 255).astype(np.uint8)).crop((0, 0, C, C)).convert("RGB"),
                (i * (C + 8), 22))
    dr.text((i * (C + 8) + 3, 7), lbl, fill=(20, 20, 20))
sheet.save("squircle-corners-compared.png")

ov = np.full((H, H, 3), 255, np.uint8)
for y in range(H):
    for ch, e in ((2, bRR[2]), (1, bSE[2])):
        x = int(round(e[y]))
        if 0 <= x < H:
            ov[y, x, ch] = 0
    x = int(round(xb[y])) if ok[y] else -1
    if 0 <= x < H:
        col = ov[y, x]
        ov[y, x] = (255, col[1] if col[1] else 255, col[2] if col[2] else 255)
Image.fromarray(ov).resize((H * 2, H * 2), Image.NEAREST).save("squircle-edge-overlay.png")
print("\nwrote squircle-corners-compared.png and squircle-edge-overlay.png")
print("  overlay: red = observed contour, blue = best circle-corner rect,")
print("           green = best superellipse (magenta/yellow where a model lands on it)")
