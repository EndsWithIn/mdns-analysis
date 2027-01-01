"""Fit the Figma/Sketch continuous-corner construction as a polygon, not a curve.

The earlier attempt at a boundary function failed because the corner curve is only
single-valued in y for a shape that fits inside the tile; the observed mask looks
oversized (its sides are clipped), so the candidate must be rasterised as a closed
polygon with a free shape size W.

Corner geometry: figma-squircle 1.1.0 / MartinRGB, from the Figma blog
"Desperately seeking squircles":
    p = (1 + s) * R, clamped to the half-side
    arcMeasure = 90 * (1 - s)
    arcLength  = sin(arcMeasure / 2) * R * sqrt(2)
    c = R * tan((90 - arcMeasure) / 4) * cos(45 s)
    d = c * tan(45 s)
    b = (p - arcLength - c - d) / 3 ,  a = 2 b
Corner: cubic (0,p)->(d, p-a-b-c), arc -> (d+al, p-a-b-c-al), cubic -> (p, 0).
"""

import io

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"
S = 450
H = 225


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def alpha_of(p):
    im = Image.open(io.BytesIO(payload(open(p, "rb").read())))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


def contour(A, th=127.5):
    out = np.full(H, np.nan)
    for y in range(H):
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


def bez(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3


def lib_params(R, s, budget):
    s_eff = min(s, budget / R - 1.0)
    p = min((1 + s) * R, budget)
    am = 90 * (1 - s_eff)
    al = np.sin(np.deg2rad(am / 2)) * R * np.sqrt(2)
    p3p4 = R * np.tan(np.deg2rad((90 - am) / 4))
    c = p3p4 * np.cos(np.deg2rad(45 * s_eff))
    d = c * np.tan(np.deg2rad(45 * s_eff))
    b = (p - al - c - d) / 3.0
    a = 2 * b
    return dict(a=a, b=b, c=c, d=d, p=p, al=al, am=am, R=R, s=s_eff)


def corner_curve(R, s, budget, npts=200):
    """points along the corner from (0, p) to (p, 0)"""
    k = lib_params(R, s, budget)
    p, a, b, c, d = k["p"], k["a"], k["b"], k["c"], k["d"]
    al, R, am = k["al"], k["R"], k["am"]
    t = np.linspace(0, 1, npts)[:, None]
    P0 = np.array([0.0, p])
    seg1 = bez(P0, np.array([0.0, p - a]), np.array([0.0, p - (a + b)]),
               np.array([d, p - (a + b + c)]), t)
    B = np.array([d, p - (a + b + c)])
    Bp = B + np.array([al, -al])
    chord = Bp - B
    L = np.linalg.norm(chord)
    mid = (B + Bp) / 2.0
    u = chord / L
    nrm = np.array([-u[1], u[0]])
    h = np.sqrt(max(R * R - (L / 2.0) ** 2, 0.0))
    best = None
    for sgn in (+1, -1):
        C = mid + sgn * h * nrm
        ang0 = np.arctan2(*(B - C)[::-1])
        ang1 = np.arctan2(*(Bp - C)[::-1])
        for dth in (np.mod(ang1 - ang0, 2 * np.pi), np.mod(ang1 - ang0, 2 * np.pi) - 2 * np.pi):
            tt = ang0 + dth * t[:, 0]
            pts = np.stack([C[0] + R * np.cos(tt), C[1] + R * np.sin(tt)], axis=1)
            mid_pt = pts[len(pts) // 2]
            # the arc must bow away from the tile corner (0,0)
            score = float(np.linalg.norm(mid_pt))
            err = abs(abs(np.rad2deg(dth)) - am)
            if err < 1e-6:
                if best is None or score > best[0]:
                    best = (score, pts)
    seg2 = best[1]
    Q0 = Bp
    seg3 = bez(Q0, Bp + np.array([c, -d]), Bp + np.array([b + c, -d]),
               np.array([d + al + a + b + c, p - (a + b + c) - al - d]), t)
    return np.vstack([seg1, seg2, seg3])


def shape_polygon(W, R, s):
    """closed outline of a W x W continuous-corner square, in its own coordinates"""
    budget = W / 2.0
    C = corner_curve(R, s, budget)
    p = lib_params(R, s, budget)["p"]
    tl = C                                   # (0,p) -> (p,0)
    tr = np.stack([W - tl[:, 0], tl[:, 1]], axis=1)[::-1]          # (W-p,0) -> (W,p)
    br = np.stack([W - C[:, 0], W - C[:, 1]], axis=1)              # (W,p) -> (W-p,W)
    bl = np.stack([C[:, 0], W - C[:, 1]], axis=1)[::-1]            # (p,W) -> (0,W-p)
    return np.vstack([tl, tr, br, bl])


def raster(poly, W, ss=4, tile=S):
    off = (tile - W) / 2.0
    pts = [(float(x + off) * ss, float(y + off) * ss) for x, y in poly]
    im = Image.new("L", (tile * ss, tile * ss), 0)
    ImageDraw.Draw(im).polygon(pts, fill=255)
    return np.asarray(im.resize((tile, tile), Image.BOX)).astype(np.float64)


obs = alpha_of("icon-check/image-2")
xbo = contour(obs)
ok = ~np.isnan(xbo)

# sanity: s = 0 must be the analytic quarter circle
P = shape_polygon(450, 100, 0.0)
m = raster(P, 450, ss=8)
xc = contour(m)
circ_r = 100.0
inner = np.clip(circ_r - (np.arange(H) + 0.5), 0, circ_r)
circ = np.where(np.arange(H) + 0.5 < circ_r,
                circ_r - np.sqrt(np.maximum(circ_r ** 2 - inner ** 2, 0)), 0.0)
sel = (np.arange(H) < 99)
print("sanity, s=0, R=100: contour differs from the analytic circle by max %.3f px, RMS %.3f px"
      % (np.abs(xc[sel] - circ[sel]).max(), float(np.sqrt(((xc[sel] - circ[sel]) ** 2).mean()))))

print("\n=== fit: free W (shape may exceed the tile), R, s ===")
best = None
for W in np.arange(440.0, 620.01, 10.0):
    for R in np.arange(90.0, 220.01, 5.0):
        for s in (0.0, 0.2, 0.4, 0.6, 0.8, 1.0):
            if R > W / 2.0:
                continue
            a = raster(shape_polygon(W, R, s), W, ss=2)
            d = a - obs
            v = float(np.sqrt((d * d).mean()))
            if best is None or v < best[0]:
                best = (v, W, R, s)
print("  coarse: RMS %.3f/255 at W = %.0f, R = %.0f, s = %.2f" % best)
for step, ss in ((2.0, 2), (0.5, 4), (0.1, 4)):
    v0, W0, R0, s0 = best
    for W in np.arange(W0 - 4 * step, W0 + 4.01 * step, step):
        for R in np.arange(R0 - 3 * step, R0 + 3.01 * step, step):
            for s in np.arange(max(0.0, s0 - 0.2), min(1.0, s0 + 0.2) + 1e-9, 0.05):
                if R > W / 2.0 or W < 300:
                    continue
                a = raster(shape_polygon(W, R, s), W, ss=ss)
                d = a - obs
                v = float(np.sqrt((d * d).mean()))
                if v < best[0]:
                    best = (v, W, R, s)
print("  refined: RMS %.3f/255 at W = %.2f, R = %.2f, s = %.3f" % best)

a = raster(shape_polygon(best[1], best[2], best[3]), best[1], ss=8)
d = a - obs
k = lib_params(best[2], best[3], best[1] / 2.0)
print("  mean|da| %.2f/255, RMS %.2f/255, area %.4f vs observed %.4f"
      % (np.abs(d).mean(), np.sqrt((d * d).mean()), a.sum() / 255 / S / S, obs.sum() / 255 / S / S))
print("  p = %.2f px, flat run %.1f px (observed %.1f), arc %.1f deg, shape %.1f px (%.1f px wider than the tile)"
      % (k["p"], best[1] - 2 * k["p"], S - 2 * xbo[0], k["am"], best[1], best[1] - S))
print("  corner radius %.1f %% of the shape side" % (100 * best[2] / best[1]))
xm = contour(a)
print("  contour RMS %.3f px (superellipse 1.109, circle 1.970)" % float(np.sqrt(((xm[ok] - xbo[ok]) ** 2).mean())))
print("\n  row  observed   figma-poly")
for row in (0, 1, 2, 4, 8, 16, 32, 64, 96, 128, 140, 160, 200):
    print("  %4d %9.2f %12.2f" % (row, xbo[row], xm[row]))

np.savez("figma-poly-fit.npz", best=np.array(best))
print("\nsaved figma-poly-fit.npz")
