"""Does the shared 450 px icon mask match Apple's squircle, or a generic rounded rect?

Reference: the alpha mask carried byte-identically by all 13 of the 450 x 450 icons
in this app (`icon-check/image-2` is one of them).

Test 1 - the contradiction test. For a rounded rectangle of radius r the flat run on
the top edge is S - 2r and the corner reaches the side after exactly r rows, so the
two numbers must agree. Observation: they do not (they differ by 30 px). That alone
rules out any circular-corner rectangle, whatever its radius.

Test 2 - fit the two families to the sub-pixel 50 % alpha contour.

  RR(r)      four quarter circles of radius r, exactly flat sides
  SE(A, n)   |X/A|^n + |Y/A|^n = 1 about the centre, clipped to the tile
             n = 2 circle, n = 4 classic squircle, n = 5 quintic (Apple's shape)
"""

import io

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


ref = alpha_of("icon-check/image-2")
assert ref.shape == (S, S)
a = ref

print("mask %dx%d  area fraction %.5f  partial-alpha px %d"
      % (S, S, a.sum() / 255.0 / (S * S), int(((a > 0) & (a < 255)).sum())))

# ---------- Test 1: the contradiction ----------
full = a > 250
row0 = np.nonzero(full[0])[0]
flat = int(row0[-1] - row0[0] + 1)
r_from_flat = (S - flat) / 2.0
col0 = np.nonzero(full[:, 0])[0]
corner_height = int(col0[0]) if len(col0) else S
print("\n=== Test 1: circular-corner rectangle is arithmetically impossible ===")
print("  flat run on the top edge (alpha>250): %d px  ->  r would be %.1f px (%.1f %%)"
      % (flat, r_from_flat, 100 * r_from_flat / S))
print("  first row where the left edge is opaque: %d px  ->  r would be %d px (%.1f %%)"
      % (corner_height, corner_height, 100 * corner_height / S))
print("  the two disagree by %.0f px - a circle cannot do this, a squircle can"
      % abs(r_from_flat - corner_height))

# ---------- sub-pixel contour ----------
def contour(a, th=127.5, n=H):
    out = np.full(n, np.nan)
    for y in range(n):
        line = a[y, :S]
        idx = np.nonzero(line >= th)[0]
        if not len(idx):
            continue
        j = int(idx[0])
        if j == 0:
            out[y] = 0.0
            continue
        a0, a1 = line[j - 1], line[j]
        out[y] = (j - 1) + 0.5 + (0.0 if a1 == a0 else (th - a0) / (a1 - a0))
    return out


xb = contour(a)
ok = ~np.isnan(xb)
rows = np.arange(H, dtype=float)
Y = rows - (S / 2.0)

print("\n=== sub-pixel contour, rows 0..3 ===")
print("  " + "  ".join("%.2f" % v for v in xb[:4]))


def rr_edge(r):
    inner = np.clip(r - rows, 0.0, r)
    e = r - np.sqrt(np.maximum(r * r - inner * inner, 0.0))
    return np.where(rows < r, e, 0.0)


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


print("\n=== Test 2: fits to the 50 %% alpha contour ===")
res = {}

res["RR r = 32 % (generic, 144 px)"] = (rms(rr_edge(0.32 * S)), rr_edge(0.32 * S))
res["RR r = 35.4 % (159 px, matches the flat run)"] = (rms(rr_edge(r_from_flat)), rr_edge(r_from_flat))
res["RR r = 28.9 % (130 px, matches the corner depth)"] = (rms(rr_edge(130.0)), rr_edge(130.0))
bRR = best(rr_edge, [(r,) for r in np.arange(20.0, 224.0, 0.05)])
res["RR best fit r = %.1f px (%.1f %%)" % (bRR[1][0], 100 * bRR[1][0] / S)] = (bRR[0], bRR[2])

res["SE n = 2 (circle) inscribed"] = (rms(se_edge(S / 2.0, 2.0)), se_edge(S / 2.0, 2.0))
res["SE n = 4 (classic squircle) inscribed"] = (rms(se_edge(S / 2.0, 4.0)), se_edge(S / 2.0, 4.0))
res["SE n = 5 (quintic, Apple's) inscribed"] = (rms(se_edge(S / 2.0, 5.0)), se_edge(S / 2.0, 5.0))
bSE5 = best(lambda n: se_edge(S / 2.0, n), [(n,) for n in np.arange(2.0, 10.0, 0.01)])
res["SE best fit, inscribed: n = %.2f" % bSE5[1][0]] = (bSE5[0], bSE5[2])
bSE = None
for n in np.arange(2.0, 10.0, 0.1):
    for A in np.arange(225.0, 240.01, 0.5):
        e = se_edge(A, n)
        s = rms(e)
        if bSE is None or s[0] < bSE[0][0]:
            bSE = (s, (A, n), e)
for n in np.arange(bSE[1][1] - 0.3, bSE[1][1] + 0.31, 0.02):
    for A in np.arange(bSE[1][0] - 1.5, bSE[1][0] + 1.51, 0.1):
        e = se_edge(A, n)
        s = rms(e)
        if s[0] < bSE[0][0]:
            bSE = (s, (A, n), e)
res["SE best fit, free amplitude: n = %.2f, A = %.1f px" % (bSE[1][1], bSE[1][0])] = (bSE[0], bSE[2])

order = sorted(res.items(), key=lambda kv: kv[1][0][0])
for lbl, (s, _e) in order:
    print("  %-52s RMS %5.2f px   max %5.1f px" % (lbl, s[0], s[1]))

print("\n  => best circle-family fit  RMS %.2f px" % bRR[0][0])
print("  => best squircle-family fit RMS %.2f px  (n = %.2f, A = %.1f px = %.1f %% of the half-side)"
      % (bSE[0][0], bSE[1][1], bSE[1][0], 100 * bSE[1][0] / (S / 2.0)))

print("\n=== area cross-check ===")
obs_area = a.sum() / 255.0 / (S * S)
print("  observed area fraction: %.5f" % obs_area)


def se_area(A, n):
    """Analytic: area of |x/A|^n + |y/A|^n <= 1 is 4 A^2 * B(1+1/n, 1+1/n)."""
    from math import gamma
    return 4 * A * A * gamma(1 + 1.0 / n) ** 2 / gamma(1 + 2.0 / n) / (S * S)


for lbl, A, n in (("SE n = 4", S / 2.0, 4.0), ("SE n = 5", S / 2.0, 5.0),
                  ("SE fitted", bSE[1][0], bSE[1][1])):
    print("  %-12s %.5f" % (lbl, se_area(A, n)))
print("  RR r = 32 %%  %.5f" % (1 - (4 - np.pi) * (0.32) ** 2))
print("  RR r = 26.3 %%  %.5f" % (1 - (4 - np.pi) * (bRR[1][0] / S) ** 2))

# ---------- visual ----------
def rr_mask(r, n=S):
    s = n * 4
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, s - 1, s - 1], radius=int(round(r * 4)), fill=255)
    return np.asarray(m.resize((n, n), Image.LANCZOS))


def se_mask(A, nn, n=S):
    g = (np.arange(n * 2) + 0.5) / 2.0 - n / 2.0
    U, V = np.meshgrid(g, g)
    inside = (np.abs(U / A) ** nn + np.abs(V / A) ** nn) <= 1.0
    return inside.astype(np.float32).reshape(n, 2, n, 2).mean(axis=(1, 3)) * 255.0


panels = [
    ("observed", a),
    ("RR r = 32%", rr_mask(0.32 * S)),
    ("RR best %.0f px" % bRR[1][0], rr_mask(bRR[1][0])),
    ("SE n=5", se_mask(S / 2.0, 5.0)),
    ("SE fit n=%.1f" % bSE[1][1], se_mask(bSE[1][0], bSE[1][1])),
]
C = 180
sheet = Image.new("RGB", (C * len(panels) + 10 * (len(panels) - 1), C + 22), (245, 245, 248))
dr = ImageDraw.Draw(sheet)
for i, (lbl, m) in enumerate(panels):
    im = Image.fromarray(np.clip(m, 0, 255).astype(np.uint8)).crop((0, 0, C, C)).convert("RGB")
    sheet.paste(im, (i * (C + 10), 22))
    dr.text((i * (C + 10) + 3, 7), lbl, fill=(20, 20, 20))
sheet.save("squircle-corners-compared.png")

d = np.abs(se_mask(bSE[1][0], bSE[1][1]) - a)
print("\n  fitted squircle vs observed, whole 450 mask: mean|da| %.2f  max %.0f  px>16: %d"
      % (d.mean(), d.max(), int((d > 16).sum())))
d2 = np.abs(rr_mask(0.32 * S) - a)
print("  generic 32 %% rounded rect vs observed:        mean|da| %.2f  max %.0f  px>16: %d"
      % (d2.mean(), d2.max(), int((d2 > 16).sum())))
print("\nwrote squircle-corners-compared.png")
