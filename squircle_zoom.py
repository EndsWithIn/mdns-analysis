"""Robustness + a readable zoom of the corner fit."""

import io

import numpy as np
from PIL import Image, ImageDraw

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


a = alpha_of("icon-check/image-2")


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


xb = contour(a)
yy = np.arange(H) + 0.5
Y = yy - S / 2.0


def rr(r):
    inner = np.clip(r - yy, 0, r)
    return np.where(yy < r, r - np.sqrt(np.maximum(r * r - inner * inner, 0)), 0.0)


def se(A, n):
    t = np.clip(1 - (np.abs(Y) / A) ** n, 0, None)
    return np.where(np.abs(Y) < A, S / 2.0 - A * t ** (1.0 / n), 0.0)


def fit(rows, fn, grid):
    b = None
    for p in grid:
        e = fn(*p) if isinstance(p, tuple) else fn(p)
        d = e[rows] - xb[rows]
        s = float(np.sqrt((d * d).mean()))
        if b is None or s < b[0]:
            b = (s, p, e)
    return b


print("stability of the fit (superellipse vs circle) on different row windows")
for lo, hi, lbl in ((0, H, "all 225 rows"), (1, H, "rows 1..224"),
                    (2, 200, "rows 2..199"), (0, 140, "rows 0..139 (corner only)")):
    rows = np.arange(lo, hi)
    rows = rows[~np.isnan(xb[rows])]
    bc = fit(rows, rr, [(r,) for r in np.arange(20.0, 224.0, 0.05)])
    bs = fit(rows, se, [(A, n) for n in np.arange(3.0, 6.01, 0.02)
                        for A in np.arange(223.0, 230.01, 0.1)])
    for n in np.arange(bs[1][1] - 0.2, bs[1][1] + 0.21, 0.005):
        for A in np.arange(bs[1][0] - 0.4, bs[1][0] + 0.41, 0.05):
            e = se(A, n)
            d = e[rows] - xb[rows]
            s = float(np.sqrt((d * d).mean()))
            if s < bs[0]:
                bs = (s, (A, n), e)
    print("  %-26s circle r=%6.1f RMS %5.2f | squircle n=%4.2f A=%6.1f RMS %5.2f"
          % (lbl, bc[1][0], bc[0], bs[1][1], bs[1][0], bs[0]))

bc = fit(np.arange(H), rr, [(r,) for r in np.arange(20.0, 224.0, 0.05)])
bs = fit(np.arange(H), se, [(A, n) for n in np.arange(3.0, 6.01, 0.02)
                            for A in np.arange(223.0, 230.01, 0.1)])

# ---- zoomed corner drawing, 4x ----
Z, C = 4, 165
W = C * Z
img = Image.new("RGB", (W, W + 30), (255, 255, 255))
dr = ImageDraw.Draw(img)
dr.rectangle([0, 0, W, W], fill=(250, 250, 252))
obs = Image.fromarray(a[:C, :C].astype(np.uint8)).convert("RGB").resize((W, W), Image.NEAREST)
img.paste(obs, (0, 30))


def draw(edge, colour, width=2):
    pts = [(int(round(edge[y] * Z)), 30 + int(round(y * Z))) for y in range(C)
           if 0 <= edge[y] <= C]
    for i in range(len(pts) - 1):
        dr.line([pts[i], pts[i + 1]], fill=colour, width=width)


draw(bc[2], (0, 90, 255), 2)
draw(bs[2], (230, 0, 60), 2)
dr.text((6, 8), "corner at 4x: red = fitted squircle (n=%.2f)   blue = best circular corner (r=%.0f px)"
        % (bs[1][1], bc[1][0]), fill=(20, 20, 20))
img.save("squircle-corner-zoom.png")

print("\nwrote squircle-corner-zoom.png")
print("report values: circle r = %.1f px = %.2f %% of the side, RMS %.2f px, max %.1f px"
      % (bc[1][0], 100 * bc[1][0] / S, bc[0], float(np.abs(bc[2] - xb).max())))
print("               squircle n = %.2f, A = %.1f px (%.2f %% of the half-side), RMS %.2f px, max %.1f px"
      % (bs[1][1], bs[1][0], 100 * bs[1][0] / (S / 2.0), bs[0], float(np.abs(bs[2] - xb).max())))
