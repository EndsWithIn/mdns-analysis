"""Name the masker: continuous-corner construction vs superellipse vs circle.

Corner curve is built exactly as figma-squircle 1.1.0 does it (src/draw.ts, from
MartinRGB/Figma_Squircles_Approximation, from the Figma blog "Desperately seeking
squircles"): from (0, p) on the left edge, a cubic, then an arc of radius R
subtending (90 * (1 - s)) degrees, then a cubic ending on (p, 0) of the top edge.

Step 0 validates that construction against the analytic circle for s = 0
(a smoothed corner with no smoothing is a plain quarter circle of radius R).
"""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
S = 450
H = 225
YY = np.arange(H) + 0.5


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


def lib_params(R, smoothing, budget):
    """figma-squircle getPathParamsForCorner, verbatim maths"""
    max_s = budget / R - 1.0
    s = min(smoothing, max_s)
    p = min((1 + smoothing) * R, budget)
    arc_measure = 90 * (1 - s)
    arc_len = np.sin(np.deg2rad(arc_measure / 2)) * R * np.sqrt(2)
    p3p4 = R * np.tan(np.deg2rad((90 - arc_measure) / 4))
    c = p3p4 * np.cos(np.deg2rad(45 * s))
    d = c * np.tan(np.deg2rad(45 * s))
    b = (p - arc_len - c - d) / 3.0
    a = 2 * b
    return dict(a=a, b=b, c=c, d=d, p=p, R=R, s=s, al=arc_len, am=arc_measure)


def corner_curve(R, smoothing, budget=None, npts=240):
    """polyline of the top-left corner from (0, p) to (p, 0), tile coords"""
    if budget is None:
        budget = S / 2.0
    k = lib_params(R, smoothing, budget)
    p, a, b, c, d, al, R = k["p"], k["a"], k["b"], k["c"], k["d"], k["al"], k["R"]
    t = np.linspace(0, 1, npts)[:, None]
    # 1. cubic from (0, p): controls (0, p-a), (0, p-(a+b)), end (d, p-(a+b+c))
    A = np.array([0.0, p])
    c1 = np.array([0.0, p - a])
    c2 = np.array([0.0, p - (a + b)])
    c3 = np.array([d, p - (a + b + c)])
    seg1 = bez(A, c1, c2, c3, t)
    # 2. arc radius R, chord (al, -al), subtending arcMeasure, centre on the interior side
    B = c3
    Bp = B + np.array([al, -al])
    chord = Bp - B
    L = np.linalg.norm(chord)
    mid = (B + Bp) / 2.0
    u = chord / L
    nrm = np.array([-u[1], u[0]])
    h = np.sqrt(max(R * R - (L / 2.0) ** 2, 0.0))
    # of the two possible centres, take the one away from the tile corner (inside the shape)
    centres = [mid + s * h * nrm for s in (+1, -1)]
    C = max(centres, key=lambda c: float(np.linalg.norm(c)))
    ang0 = np.arctan2(*(B - C)[::-1])
    ang1 = np.arctan2(*(Bp - C)[::-1])
    deltas = (np.mod(ang1 - ang0, 2 * np.pi), np.mod(ang1 - ang0, 2 * np.pi) - 2 * np.pi)
    dth = min(deltas, key=lambda dd: abs(abs(np.rad2deg(dd)) - k["am"]))
    tt = ang0 + dth * t[:, 0]
    seg2 = np.stack([C[0] + R * np.cos(tt), C[1] + R * np.sin(tt)], axis=1)
    # 3. cubic from Bp: controls Bp + (c, -d), Bp + (b+c, -d), end (p, 0)
    Q0 = Bp
    Q1 = Bp + np.array([c, -d])
    Q2 = Bp + np.array([b + c, -d])
    Q3 = np.array([d + al + a + b + c, p - (a + b + c) - al - d])
    seg3 = bez(Q0, Q1, Q2, Q3, t)
    return np.vstack([seg1, seg2, seg3])


def boundary_from_curve(P, inset=0.0, rows=H):
    """left boundary x(y) of the tile: from the corner curve, then the straight side"""
    x = P[:, 0] + inset
    y = P[:, 1] + inset
    out = np.full(rows, np.nan)
    for yi, xi in zip(y, x):
        if 0 <= yi < rows:
            r = int(np.floor(yi))
            if np.isnan(out[r]) or xi < out[r]:
                out[r] = xi
    # rows above the curve's top: the curve has left the tile, so x = inset (the side)
    ymax = np.nanmax(y)
    out[np.arange(rows) > ymax] = inset
    # fill any unsampled gaps by interpolation over rows
    idx = np.arange(rows)
    good = ~np.isnan(out)
    if good.sum() < rows:
        out = np.interp(idx, idx[good], out[good])
    return out


# ---------------- step 0: validate against a plain rounded rect ----------------------
print("=== step 0: does the port reduce to a quarter circle at smoothing 0? ===")
for R in (100.0, 60.0):
    P = corner_curve(R, 0.0)
    xb = boundary_from_curve(P)
    inner = np.clip(R - YY, 0.0, R)
    circ = np.where(YY < R, R - np.sqrt(np.maximum(R * R - inner ** 2, 0.0)), 0.0)
    m = YY < R * 0.999
    print("  R = %5.1f : max deviation from the analytic circle %.4f px, RMS %.4f px"
          % (R, np.abs(xb[m] - circ[m]).max(), float(np.sqrt(((xb[m] - circ[m]) ** 2).mean()))))

obs = alpha_of("icon-check/image-2")
xbo = contour(obs)
ok = ~np.isnan(xbo)


def rms(xb):
    m = ok & ~np.isnan(xb)
    return float(np.sqrt(((xb[m] - xbo[m]) ** 2).mean())) if m.sum() > 200 else 1e9


print("\n=== A. continuous corner, R and smoothing fitted (library geometry, no free inset) ===")
best = None
for R in np.arange(70.0, 200.01, 2.0):
    for sm in np.arange(0.0, 1.001, 0.05):
        v = rms(boundary_from_curve(corner_curve(R, float(sm))))
        if best is None or v < best[0]:
            best = (v, R, float(sm))
print("  coarse RMS %.3f px at R = %.1f, s = %.2f" % best)
for step, ns, nr in ((1.0, 0.02, 1.0), (0.2, 0.004, 0.2), (0.05, 0.001, 0.05)):
    v0, R0, s0 = best
    for R in np.arange(R0 - 4 * nr, R0 + 4.01 * nr, nr):
        for sm in np.arange(max(0.0, s0 - 4 * ns), min(1.0, s0 + 4 * ns) + 1e-12, ns):
            v = rms(boundary_from_curve(corner_curve(R, float(sm))))
            if v < best[0]:
                best = (v, R, float(sm))
k = lib_params(best[1], best[2], S / 2.0)
print("  refined RMS %.3f px at R = %.2f, s = %.3f" % best)
print("  -> p = %.2f px (flat run %.1f px, observed %.1f), arc %.1f deg, 90%% circle-rate limit %s"
      % (k["p"], S - 2 * k["p"], S - 2 * xbo[0], k["am"], "not hit" if k["s"] == best[2] else "HIT"))

print("\n=== B. superellipse ===")
Y = YY - S / 2.0


def se(A, n):
    t = np.clip(1.0 - (np.abs(Y) / A) ** n, 0.0, None)
    return np.where(np.abs(Y) < A, S / 2.0 - A * t ** (1.0 / n), 0.0)


bB = None
for n in np.arange(3.4, 5.21, 0.01):
    for A in np.arange(223.0, 229.51, 0.05):
        v = rms(se(A, n))
        if bB is None or v < bB[0]:
            bB = (v, A, n)
print("  RMS %.3f px at n = %.2f, A = %.2f px" % (bB[0], bB[2], bB[1]))

print("\n=== C. circular corner ===")
bC = None
for rr in np.arange(80.0, 170.0, 0.05):
    inner = np.clip(rr - YY, 0.0, rr)
    v = rms(np.where(YY < rr, rr - np.sqrt(np.maximum(rr * rr - inner ** 2, 0.0)), 0.0))
    if bC is None or v < bC[0]:
        bC = (v, rr)
print("  RMS %.3f px at r = %.2f px (%.2f %% of the side)" % (bC[0], bC[1], 100 * bC[1] / S))

print("\n=== ranking on the same 50 %% contour (%d rows) ===" % int(ok.sum()))
rows = [("continuous corner (Figma-style Bezier)", best[0], "R = %.2f, s = %.3f" % (best[1], best[2])),
        ("superellipse", bB[0], "n = %.2f, A = %.2f px" % (bB[2], bB[1])),
        ("circular corner", bC[0], "r = %.2f px (%.2f %%)" % (bC[1], 100 * bC[1] / S))]
for name, v, par in sorted(rows, key=lambda z: z[1]):
    print("  %-38s RMS %6.3f px   %s" % (name, v, par))

bA = boundary_from_curve(corner_curve(best[1], best[2]))
bCx = np.where(YY < bC[1], bC[1] - np.sqrt(np.maximum(bC[1] ** 2 - np.clip(bC[1] - YY, 0, bC[1]) ** 2, 0)), 0.0)
bBx = se(bB[1], bB[2])
print("\n=== row-by-row ===")
print("  row  observed   figma    superell    circle")
for row in (0, 1, 2, 4, 8, 16, 32, 64, 96, 128, 140, 160, 200):
    print("  %4d %9.2f %8.2f %11.2f %9.2f" % (row, xbo[row], bA[row], bBx[row], bCx[row]))

np.savez("squircle-families.npz", figma=np.array([best[1], best[2]]),
         se=np.array([bB[1], bB[2]]), circ=np.array([bC[1]]))
print("\nsaved squircle-families.npz")
