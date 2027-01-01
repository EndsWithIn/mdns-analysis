"""Which geometric model produces the 450 px alpha mask the icons share?

Reference: the alpha mask carried byte-identically by all 13 of the 450 x 450
icons in this app (`icon-check/image-2` is one of them).

Coverage is computed analytically per scanline (16 subsampled rows, exact
sub-pixel column coverage), so a model costs microseconds and a full
parameter sweep is cheap.

Models, side length S = 450 px, tile normalised to [-1, 1]:
  A  rounded rectangle, corner radius r
  B  superellipse inscribed in the tile, exponent n
  C  superellipse of amplitude a > 1, corners clipped by the tile (2 params)
     - the family Apple's icon shape belongs to: flat sides, superelliptic corner
  D  Apple-style 22.37 % radius, for reference
"""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
S = 450
Q = 225          # compare the top-left quadrant
SSY = 32         # sub-sampled rows per pixel row


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def alpha_of(path):
    im = Image.open(io.BytesIO(payload(open(path, "rb").read())))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float32)


ref = alpha_of("icon-check/image-2")
assert ref.shape == (S, S)
refq = ref[:Q, :Q]
print("reference mask: %dx%d, %d distinct alpha values, %d partially transparent px"
      % (S, S, len(np.unique(ref)), int(((ref > 0) & (ref < 255)).sum())))
op = np.nonzero(ref[0] > 250)[0]
print("row 0 opaque span: %d..%d -> flat top %.0f px (%.1f %% of the side)"
      % (op[0], op[-1], op[-1] - op[0] + 1, 100.0 * (op[-1] - op[0] + 1) / S))
print("coverage = area / S^2 : %.5f" % (ref.sum() / 255.0 / (S * S)))

ys = (np.arange(Q * SSY) + 0.5) / SSY        # pixel-centre rows, in px from the top edge
xs = np.arange(Q, dtype=np.float64)          # pixel column left edges
ya = (ys + 0.5) / S                          # 0..0.5 down the tile
xa = xs / S


def coverage(edge_px):
    """edge_px: x of the shape boundary for each sampled row.
    Columns left of the boundary are empty, so coverage runs the other way."""
    c = 1.0 - np.clip(edge_px[:, None] - xs[None, :], 0.0, 1.0)
    return (c.reshape(Q, SSY, Q).mean(axis=1) * 255.0).astype(np.float32)


def m_rounded(r):
    """r in px"""
    y = ys
    inner = np.clip(r - y, 0.0, r)
    edge = r - np.sqrt(np.maximum(r * r - inner * inner, 0.0))
    edge = np.where(y < r, edge, 0.0)
    return coverage(edge)


def m_super(n, a=1.0):
    """superellipse |x/a|^n + |y/a|^n = 1 in half-tile units; corners clipped to the tile"""
    ay = np.minimum(ya, 0.5)
    t = np.clip(1.0 - (ay / a) ** n, 0.0, None)
    half = a * t ** (1.0 / n)          # half-width where the curve meets this row
    edge = (0.5 - half) * S
    return coverage(np.clip(edge, 0.0, Q))


def stats(m):
    d = np.abs(m - refq)
    a1, a2 = m > 127, refq > 127
    iou = (a1 & a2).sum() / max(1, (a1 | a2).sum())
    return float(d.mean()), float(d.max()), float(iou)


def contour(a, th=127):
    out = np.full(Q, -1.0)
    for y in range(Q):
        i = np.nonzero(a[y] > th)[0]
        if len(i):
            out[y] = i[0]
    return out


ref_c = contour(refq)


def edge_err(m):
    c = contour(m)
    e = np.abs(c - ref_c)
    e = e[ref_c >= 0]
    return float(np.mean(e)), float(np.max(e))


print("\n=== D. reference shapes ==")
for lbl, m in (("rounded rect, r = 22.37 %% (100.7 px)", m_rounded(0.2237 * S)),
               ("superellipse n = 5, inscribed", m_super(5.0)),
               ("superellipse n = 4, inscribed", m_super(4.0))):
    mn, mx, iou = stats(m)
    em, ex = edge_err(m)
    print("  %-38s mean|da| %6.2f  max %4.0f  IoU %.5f  edge err %.2f/%.1f px"
          % (lbl, mn, mx, iou, em, ex))

print("\n=== A. rounded rectangle, r sweep ===")
bestA = min(((r, stats(m_rounded(r)), m_rounded(r)) for r in np.arange(20, 225, 0.5)),
            key=lambda t: t[1][0])
em, ex = edge_err(bestA[2])
print("  best r = %.1f px (%.2f %% of the side)  mean|da| %.2f  max %.0f  IoU %.5f  edge err %.2f/%.1f"
      % (bestA[0], 100 * bestA[0] / S, bestA[1][0], bestA[1][1], bestA[1][2], em, ex))

print("\n=== B. superellipse inscribed, n sweep ===")
bestB = min(((n, stats(m_super(n)), m_super(n)) for n in np.arange(2, 14.01, 0.05)),
            key=lambda t: t[1][0])
em, ex = edge_err(bestB[2])
print("  best n = %.2f  mean|da| %.2f  max %.0f  IoU %.5f  edge err %.2f/%.1f"
      % (bestB[0], bestB[1][0], bestB[1][1], bestB[1][2], em, ex))

print("\n=== C. superellipse with amplitude, 2-parameter sweep ===")
bestC = None
for n in np.arange(2.0, 16.01, 0.5):
    for a in np.arange(0.55, 1.601, 0.02):
        m = m_super(n, a)
        sc = stats(m)
        if bestC is None or sc[0] < bestC[1][0]:
            bestC = ((n, a), sc, m)
print("  coarse: n = %.1f, a = %.2f  mean|da| %.2f" % (bestC[0][0], bestC[0][1], bestC[1][0]))

n0, a0 = bestC[0]
for n in np.arange(max(2.0, n0 - 0.7), n0 + 0.71, 0.05):
    for a in np.arange(a0 - 0.05, a0 + 0.051, 0.002):
        m = m_super(n, a)
        sc = stats(m)
        if sc[0] < bestC[1][0]:
            bestC = ((n, a), sc, m)
em, ex = edge_err(bestC[2])
print("  refined: n = %.2f, a = %.3f  mean|da| %.2f  max %.0f  IoU %.5f  edge err %.2f/%.1f"
      % (bestC[0][0], bestC[0][1], bestC[1][0], bestC[1][1], bestC[1][2], em, ex))

print("\n=== coverage (area fraction) ===")
for lbl, m in (("observed", refq), ("A best", bestA[2]), ("B best", bestB[2]),
               ("C best", bestC[2]), ("Apple 22.37 %", m_rounded(0.2237 * S))):
    print("  %-14s %.5f" % (lbl, m.sum() / 255.0 / (Q * Q)))

print("\n=== alpha=127 contour by row (px from the left edge) ===")
print("  row : observed  A(best r)  B(best n)  C(n,a)")
for y in (0, 1, 2, 3, 4, 6, 8, 12, 16, 24, 32, 48, 64, 96, 128, 160, 200):
    print("  %3d : %8.0f %10.0f %10.0f %8.0f"
          % (y, ref_c[y], contour(bestA[2])[y], contour(bestB[2])[y], contour(bestC[2])[y]))

print("\n=== flat-side check: rows where the observed contour has reached column 0 ===")
zero = np.nonzero(ref_c <= 0)[0]
print("  first row with the left edge fully opaque: %d px down (%.0f %% of the side)" % (zero[0], 100 * zero[0] / S))
zeroC = np.nonzero(contour(bestC[2]) <= 0)[0]
zeroA = np.nonzero(contour(bestA[2]) <= 0)[0]
print("  model C reaches it at row %d, model A at row %d" % (zeroC[0], zeroA[0]))

np.save("squircle-bestC.npy", bestC[2])

ov = np.full((Q, Q, 3), 255, np.uint8)
for ch, m in ((2, bestA[2]), (1, bestC[2])):
    c = contour(m)
    for y in range(Q):
        x = int(c[y])
        if 0 <= x < Q:
            ov[y, x, ch] = 0
for y in range(Q):
    x = int(ref_c[y])
    if 0 <= x < Q:
        ov[y, x, 0] = 255
        ov[y, x, 1] = 0 if ov[y, x, 1] else 255
        ov[y, x, 2] = 0 if ov[y, x, 2] else 255
Image.fromarray(ov).resize((Q * 2, Q * 2), Image.NEAREST).save("squircle-edge-overlay.png")

sheet = Image.new("L", (Q * 3 + 24, Q), 255)
for i, m in enumerate((refq, bestA[2], bestC[2])):
    sheet.paste(Image.fromarray((m - m.min()).astype(np.uint8) if m.max() > 0 else np.zeros((Q, Q), np.uint8)),
                (i * (Q + 12), 0))
sheet.save("squircle-corner-ref-vs-models.png")
print("\nwrote squircle-edge-overlay.png, squircle-corner-ref-vs-models.png")
