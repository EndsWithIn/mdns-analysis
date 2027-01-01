"""Fit the geometry of the 450 px icon mask: circular-arc rounded rect vs squircle.

Reference mask: the alpha carried byte-identically by all 13 of the 450 x 450 icons
in this app (`icon-check/image-2` is one of them).

Method: recover the shape boundary as a sub-pixel contour from the alpha channel
(linear interpolation of the 50 % alpha crossing), then fit two families:

  RR(r)     rounded rectangle - four quarter circles of radius r, exactly flat sides
  SE(A, n)  superellipse |X/A|^n + |Y/A|^n = 1 about the centre, clipped to the tile
            (n = 2 is a circle, n = 4 the classic squircle, n > 4 increasingly square;
             A > half the side is what gives a squircle flat-looking sides)
"""

import io

import numpy as np
from PIL import Image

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


ref = alpha_of("icon-check/image-2")
assert ref.shape == (S, S)
print("mask %dx%d: %d distinct alpha values, %d partial px, area fraction %.5f"
      % (S, S, len(np.unique(ref)), int(((ref > 0) & (ref < 255)).sum()),
         ref.sum() / 255.0 / (S * S)))


def crossings(rows, cols=H, th=127.5):
    """Boundary x per pixel row, from the alpha crossing at th (left half)."""
    out = np.full(len(rows), np.nan)
    for i, y in enumerate(rows):
        line = ref[y, :cols]
        idx = np.nonzero(line >= th)[0]
        if not len(idx):
            continue
        j = idx[0]
        if j == 0:
            out[i] = 0.0
            continue
        a0, a1 = line[j - 1], line[j]
        frac = 0.0 if a1 == a0 else (th - a0) / (a1 - a0)
        out[i] = (j - 1) + 0.5 + frac          # pixel centre + fraction
    return out


rows = np.arange(0, H)
xb = crossings(rows)
ok = ~np.isnan(xb)
print("contour points recovered: %d of %d rows" % (ok.sum(), len(rows)))
print("  first rows (x of the 50 %% alpha contour):", np.round(xb[:8], 2).tolist())
print("  reaches x = 0 at row:", int(np.nonzero((xb <= 0) & ok)[0][0]))
Y = rows - S / 2.0          # signed distance from the horizontal centre


def rr_edge(r):
    yy = rows.astype(float)
    inner = np.clip(r - yy, 0.0, r)
    e = r - np.sqrt(np.maximum(r * r - inner * inner, 0.0))
    return np.where(yy < r, e, 0.0)


def se_edge(A, n):
    ay = np.abs(Y)
    t = np.clip(1.0 - (ay / A) ** n, 0.0, None)
    half = A * t ** (1.0 / n)
    return np.where(ay < A, S / 2.0 - half, 0.0)


def fit(edge_fn, params):
    best = None
    for p in params:
        e = edge_fn(*p) if isinstance(p, tuple) else edge_fn(p)
        d = e[ok] - xb[ok]
        s = float(np.sqrt((d * d).mean()))
        if best is None or s < best[0]:
            best = (s, p, e)
    return best


print("\n=== RR: rounded rectangle, radius sweep ===")
bestRR = fit(rr_edge, [(r,) for r in np.arange(10.0, 225.0, 0.05)])
print("  best r = %.2f px (%.2f %% of the side)   RMS edge error %.2f px"
      % (bestRR[1][0], 100 * bestRR[1][0] / S, bestRR[0]))

print("\n=== SE: superellipse, (A, n) sweep (coarse then refine) ===")
bestSE = None
for n in np.arange(2.0, 12.01, 0.25):
    for A in np.arange(225.0, 340.0, 2.0):
        e = se_edge(A, n)
        d = e[ok] - xb[ok]
        s = float(np.sqrt((d * d).mean()))
        if bestSE is None or s < bestSE[0]:
            bestSE = (s, (A, n), e)
A0, n0 = bestSE[1]
for n in np.arange(max(2.0, n0 - 0.6), n0 + 0.61, 0.02):
    for A in np.arange(A0 - 4, A0 + 4.01, 0.2):
        e = se_edge(A, n)
        d = e[ok] - xb[ok]
        s = float(np.sqrt((d * d).mean()))
        if s < bestSE[0]:
            bestSE = (s, (A, n), e)
print("  best A = %.2f px, n = %.3f   RMS edge error %.2f px" % (bestSE[1][0], bestSE[1][1], bestSE[0]))
print("  A / half-side = %.4f  -> the curve is %.1f %% larger than the tile, corners clipped"
      % (bestSE[1][0] / (S / 2.0), 100 * (bestSE[1][0] / (S / 2.0) - 1)))

print("\n=== verdict on the two families ===")
print("  rounded rect (1 param): RMS %.2f px   max %.1f px"
      % (bestRR[0], np.abs(bestRR[2][ok] - xb[ok]).max()))
print("  superellipse (2 params): RMS %.2f px   max %.1f px"
      % (bestSE[0], np.abs(bestSE[2][ok] - xb[ok]).max()))
print("  ratio of RMS errors: %.1fx in favour of the superellipse"
      % (bestRR[0] / bestSE[0] if bestSE[0] else float("inf")))

print("\n=== rows where each model departs most ===")
for lbl, e in (("RR", bestRR[2]), ("SE", bestSE[2])):
    d = np.abs(e - xb)
    d[~ok] = 0
    top = np.argsort(d)[-4:][::-1]
    print("  %s:" % lbl, [(int(r), round(float(xb[r]), 1), round(float(e[r]), 1)) for r in top])

print("\n=== contour vs models ===")
print("  row :  observed    RR(r)     SE(A,n)")
for y in (0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 160, 200, 224):
    print("  %3d : %9.2f %8.2f %10.2f" % (y, xb[y], bestRR[2][y], bestSE[2][y]))

print("\n=== area check ===")
print("  observed area fraction %.5f" % (ref.sum() / 255.0 / (S * S)))
print("  Taylor series for the fitted superellipse: %.5f"
      % (4 * bestSE[1][0] ** 2 * (np.math.gamma(1 + 1 / bestSE[1][1]) ** 2 if hasattr(np, "math") else 0) / (S * S)))

np.save("mask-contour.npy", np.vstack([rows, xb]))
np.savez("mask-fit.npz", rr=bestRR[2], se=bestSE[2], xb=xb, rows=rows,
         rr_r=bestRR[1][0], se_A=bestSE[1][0], se_n=bestSE[1][1])

ov = np.full((H, H, 3), 255, np.uint8)
for ch, e, lo, hi in ((2, bestRR[2], 0, 0), (1, bestSE[2], 0, 0)):
    for y in range(H):
        if 0 <= e[y] < H:
            ov[y, int(round(e[y])), ch] = 0
for y in range(H):
    if ok[y] and 0 <= xb[y] < H:
        col = ov[y, int(round(xb[y]))]
        ov[y, int(round(xb[y]))] = (255, col[1] if col[1] else 255, col[2] if col[2] else 255)
Image.fromarray(ov).resize((H * 2, H * 2), Image.NEAREST).save("squircle-edge-overlay.png")

sheet = Image.new("L", (H * 3 + 24, H), 255)
sheet.paste(Image.fromarray(ref[:H, :H].astype(np.uint8)), (0, 0))
for i, e in enumerate((bestRR[2], bestSE[2])):
    img = np.zeros((H, H), np.uint8)
    for y in range(H):
        x = int(round(e[y]))
        if 0 <= x < H:
            img[y, x] = 255
    sheet.paste(Image.fromarray(img), ((i + 1) * (H + 12), 0))
sheet.save("squircle-corner-ref-vs-models.png")
print("\nwrote squircle-edge-overlay.png (red = observed contour, blue = rounded rect,")
print("     green = superellipse; magenta/yellow where they coincide)")
print("wrote squircle-corner-ref-vs-models.png (mask quadrant | RR contour | SE contour)")
