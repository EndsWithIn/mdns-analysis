"""Name the masker: fit Figma / MartinRGB continuous-corner construction to the mask.

The geometry below is a direct port of the reference implementation (figma-squircle
1.1.0, src/draw.ts, itself from MartinRGB's Figma_Squircles_Approximation, from the
Figma blog "Desperately seeking squircles"):

    p = (1 + smoothing) * R                      (clamped to the half-side budget)
    arcMeasure      = 90 * (1 - smoothing)
    arcSectionLength = sin(arcMeasure/2) * R * sqrt(2)
    p3ToP4Distance  = R * tan((90 - arcMeasure) / 4)
    c = p3ToP4Distance * cos(45 * smoothing)
    d = c * tan(45 * smoothing)
    b = (p - arcSectionLength - c - d) / 3 , a = 2b

corner profile (top-left, from (p,0) to (0,p)):
    cubic  -> arc(R, arcMeasure) -> cubic
"""

import io

import numpy as np
from PIL import Image
from scipy.optimize import minimize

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


def bezier(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3


def corner_params(R, smoothing, budget):
    if R <= 0:
        return None
    s = smoothing
    max_s = budget / R - 1.0
    if max_s < s:
        s = max_s
    p = (1 + s) * R
    arc_measure = 90 * (1 - s)
    arc_len = np.sin(np.deg2rad(arc_measure / 2)) * R * np.sqrt(2)
    p3p4 = R * np.tan(np.deg2rad((90 - arc_measure) / 4))
    c = p3p4 * np.cos(np.deg2rad(45 * s))
    d = c * np.tan(np.deg2rad(45 * s))
    b = (p - arc_len - c - d) / 3.0
    a = 2 * b
    return dict(p=p, a=a, b=b, c=c, d=d, R=R, s=s, arc_len=arc_len, arc_measure=arc_measure)


def corner_curve(R, smoothing, budget=H, inset=0.0, npts=160):
    """top-left corner boundary, from (inset+p, inset) to (inset, inset+p)"""
    cp = corner_params(R, smoothing, budget)
    if cp is None:
        return None, None
    p, a, b, c, d, arc_len, arc_measure = cp["p"], cp["a"], cp["b"], cp["c"], cp["d"], cp["arc_len"], cp["arc_measure"]
    # points in corner-local coords measured from the corner (0,0) at top-left
    # segment 1 (cubic), starting at (p, 0) - reverse of the library's last cubic
    P0 = np.array([p, 0.0])
    P1 = np.array([p - (a + b + c), d])            # mirrored control point
    P2 = np.array([p - (a + b), d])
    P3 = np.array([p - (a + b + c), a + b + c])
    # the library: from (0,p): c 0 -a / 0 -(a+b) / d -(a+b+c) -> (d, p-(a+b+c))
    # reversed: from (d, p-(a+b+c)) back to (0,p):
    #   control points (d, p-c), (d, p-(b+c)), (0, p-(a+b+c))
    # so in corner-local coords the chain is (0,p) <- ... <- (d, p-(a+b+c)) <- arc <- (p,0)
    t = np.linspace(0, 1, npts)[:, None]
    P0 = np.array([0.0, p])
    P1 = np.array([0.0, p - a])
    P2 = np.array([0.0, p - (a + b)])
    P3 = np.array([d, p - (a + b + c)])
    seg1 = bezier(P0, P1, P2, P3, t)
    # arc from (d, p-(a+b+c)) to (d+arc_len, p-(a+b+c)-arc_len), radius R, sweep 1
    Aa = np.array([d, p - (a + b + c)])
    Bb = np.array([d + arc_len, p - (a + b + c) - arc_len])
    mid = (Aa + Bb) / 2.0
    v = Bb - Aa
    L = np.linalg.norm(v)
    u = v / L
    perp = np.array([-u[1], u[0]])
    h = np.sqrt(max(R * R - (L / 2.0) ** 2, 0.0))
    cand = []
    for sgn in (+1, -1):
        C = mid + sgn * h * perp
        # arc midpoint of the small arc, towards the corner
        ang0 = np.arctan2(*(Aa - C)[::-1])
        ang1 = np.arctan2(*(Bb - C)[::-1])
        # sample the short way
        for dth in (np.mod(ang1 - ang0, 2 * np.pi), np.mod(ang1 - ang0, 2 * np.pi) - 2 * np.pi):
            tt = ang0 + dth * np.linspace(0, 1, npts)
            pts = np.stack([C[0] + R * np.cos(tt), C[1] + R * np.sin(tt)], axis=1)
            cand.append((abs(abs(dth) - np.deg2rad(arc_measure)), pts))
    cand.sort(key=lambda z: z[0])
    seg2 = cand[0][1]
    # segment 3 (cubic) from Bb to (p, 0)
    Q0 = Bb
    Q1 = np.array([d + arc_len, p - (a + b + c) - c])
    Q2 = np.array([d + arc_len + b + c, 0.0])
    Q3 = np.array([d + arc_len + a + b + c, 0.0])
    seg3 = bezier(Q0, Q1, Q2, Q3, t)
    pts = np.vstack([seg1, seg2, seg3])
    x = pts[:, 0] + inset
    y = pts[:, 1] + inset
    return x, y


def boundary(xc, yc, inset):
    """left boundary x(y) for y in [0, H), from the sampled corner curve"""
    order = np.argsort(yc)
    ys, xs = yc[order], xc[order]
    keep = np.concatenate([[True], np.diff(ys) > 1e-9])
    ys, xs = ys[keep], xs[keep]
    yy = np.arange(H) + 0.5
    xb = np.interp(yy, ys, xs, left=xs[0], right=inset)
    xb = np.where(yy >= ys[-1], inset, xb)
    return xb


obs = alpha_of("icon-check/image-2")
xbo = contour(obs)
ok = ~np.isnan(xbo)
print("observed 50 %% contour: rows %d..%d, first-row crossing %.2f, flat side from row %d"
      % (int(np.argmax(~np.isnan(xbo))), int(H - np.argmax(~np.isnan(xbo[::-1])) - 1),
         xbo[0], int(np.argmax(xbo <= 0.01))))


def score(R, smoothing, inset=0.0):
    xc, yc = corner_curve(R, smoothing, inset=inset)
    if xc is None:
        return 1e9
    xb = boundary(xc, yc, inset)
    dd = xb[ok] - xbo[ok]
    return float(np.sqrt((dd * dd).mean()))


print("\n=== coarse grid: corner radius R x smoothing s ===")
best = None
for R in np.arange(55.0, 145.1, 2.0):
    for sm in np.arange(0.0, 1.001, 0.025):
        v = score(R, sm)
        if best is None or v < best[0]:
            best = (v, R, sm)
print("  best RMS %.3f px at R = %.1f, smoothing = %.3f" % best)

r = minimize(lambda z: score(max(z[0], 1.0), float(np.clip(z[1], 0, 1)), float(np.clip(z[2], -3, 2))),
             x0=[best[1], best[2], 0.0], method="Nelder-Mead",
             options={"xatol": 1e-3, "fatol": 1e-4, "maxiter": 400})
R, sm, inset = max(r.x[0], 1.0), float(np.clip(r.x[1], 0, 1)), float(np.clip(r.x[2], -3, 2))
print("  refined: R = %.2f px, smoothing = %.3f, inset = %.2f px -> RMS %.3f px  (%s)"
      % (R, sm, inset, r.fun, "converged" if r.success else r.message))
cp = corner_params(R, sm, H)
print("  derived: p = %.2f px (flat run %.1f px), arcMeasure = %.1f deg, R = %.2f (%.1f %% of the side)"
      % (cp["p"], S - 2 * cp["p"], cp["arc_measure"], R, 100 * R / S))
print("  s clamped to %.3f (budget %.0f / R - 1 = %.3f)" % (cp["s"], H, H / R - 1))

xc, yc = corner_curve(R, sm, inset=inset)
xb = boundary(xc, yc, inset)
dd = xb - xbo
print("  residual: mean %+.3f, RMS %.3f, max|%.2f| px" % (dd[ok].mean(), np.sqrt((dd[ok] ** 2).mean()),
                                                          np.abs(dd[ok]).max()))
print("\n  row   observed   figma-curve   delta")
for row in (0, 1, 2, 4, 8, 16, 32, 64, 96, 128, 160, 200):
    print("  %4d  %8.2f   %11.2f   %+6.2f" % (row, xbo[row], xb[row], xb[row] - xbo[row]))

# ---- comparison with the other candidate families, same metric ----
yy = np.arange(H) + 0.5
Y = yy - S / 2.0


def se_fit():
    def e(A, n):
        t = np.clip(1.0 - (np.abs(Y) / A) ** n, 0.0, None)
        return np.where(np.abs(Y) < A, S / 2.0 - A * t ** (1.0 / n), 0.0)
    b = None
    for n in np.arange(3.0, 6.51, 0.02):
        for A in np.arange(218.0, 234.01, 0.25):
            d = e(A, n)[ok] - xbo[ok]
            s = float(np.sqrt((d * d).mean()))
            if b is None or s < b[0]:
                b = (s, A, n)
    return b


def circ_fit():
    def e(rr):
        inner = np.clip(rr - yy, 0.0, rr)
        return np.where(yy < rr, rr - np.sqrt(np.maximum(rr * rr - inner * inner, 0.0)), 0.0)
    b = None
    for rr in np.arange(60.0, 180.0, 0.05):
        d = e(rr)[ok] - xbo[ok]
        s = float(np.sqrt((d * d).mean()))
        if b is None or s < b[0]:
            b = (s, rr)
    return b


seb = se_fit()
cb = circ_fit()
print("\n=== same 50 %% contour, candidate families ===")
print("  Figma/MartinRGB continuous corner: R = %.1f, s = %.2f  -> RMS %.3f px" % (R, sm, r.fun))
print("  superellipse n = %.2f, A = %.1f                -> RMS %.3f px" % (seb[2], seb[1], seb[0]))
print("  circular corner r = %.1f                        -> RMS %.3f px" % (cb[1], cb[0]))
rr0 = 0.2238 * S
inner0 = np.clip(rr0 - yy, 0.0, rr0)
e0 = np.where(yy < rr0, rr0 - np.sqrt(np.maximum(rr0 * rr0 - inner0 ** 2, 0.0)), 0.0)
rms0 = float(np.sqrt(((e0[ok] - xbo[ok]) ** 2).mean()))
print("  plain rounded rect at 22.4 %% (the store icon)   -> RMS %.3f px" % rms0)
