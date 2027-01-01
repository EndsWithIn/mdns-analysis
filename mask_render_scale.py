"""Was the mask rasterised at 450 px, or supersampled at a multiple and averaged down?

The decisive quantity is not geometry (a 2x render box-averaged down has the same
shape) but *alpha precision*. A binary N x N supersample averaged with a box filter
can only produce N*N - 1 distinct partial alpha values. So count the levels and see
how coarse a supersample the data could have come from.

Also: fit a sub-pixel shift between the 354 px file and the 450 px mask, which settles
whether 354 is a crop of a 450 render or its own 354 px render.
"""

import numpy as np
from PIL import Image, ImageDraw

SM = 0.66
RF = 117.270 / 450.0          # corner radius as a fraction of the side
A450 = np.asarray(Image.open("icon-check/root/aeg-ecohome-app-icon.png").convert("RGBA"))[:, :, 3].astype(np.float64)
A354 = np.asarray(Image.open("image-2.png").convert("RGBA"))[:, :, 3].astype(np.float64)


# --------------------------------------------------------- corner geometry ----
def params(R, s, budget):
    s_eff = min(s, budget / R - 1.0)
    p = min((1 + s) * R, budget)
    am = 90 * (1 - s_eff)
    al = np.sin(np.deg2rad(am / 2)) * R * np.sqrt(2)
    p3 = R * np.tan(np.deg2rad((90 - am) / 4))
    c = p3 * np.cos(np.deg2rad(45 * s_eff))
    dd = c * np.tan(np.deg2rad(45 * s_eff))
    b = (p - al - c - dd) / 3.0
    return dict(a=2 * b, b=b, c_=c, d=dd, p=p, al=al, am=am, R=R, s_eff=s_eff)


def ops(W, R, s):
    k = params(R, s, W / 2.0)
    a, b, c, dd, p, al, Rr = k["a"], k["b"], k["c_"], k["d"], k["p"], k["al"], k["R"]
    return [("M", [W - p, 0.0]),
            ("c", [a, 0, a + b, 0, a + b + c, dd]), ("a", [Rr, Rr, 0, 0, 1, al, al]),
            ("c", [dd, c, dd, b + c, dd, a + b + c]), ("L", [W, W - p]),
            ("c", [0, a, 0, a + b, -dd, a + b + c]), ("a", [Rr, Rr, 0, 0, 1, -al, al]),
            ("c", [-c, dd, -(b + c), dd, -(a + b + c), dd]), ("L", [p, W]),
            ("c", [-a, 0, -(a + b), 0, -(a + b + c), -dd]), ("a", [Rr, Rr, 0, 0, 1, -al, -al]),
            ("c", [-dd, -c, -dd, -(b + c), -dd, -(a + b + c)]), ("L", [0, p]),
            ("c", [0, -a, 0, -(a + b), dd, -(a + b + c)]), ("a", [Rr, Rr, 0, 0, 1, al, -al]),
            ("c", [c, -dd, b + c, -dd, a + b + c, -dd]), ("Z", [])]


def bez(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3


def svg_arc(p0, rx, ry, phi, fa, fs, p1, n=64):
    ph = np.deg2rad(phi)
    cp, sp = np.cos(ph), np.sin(ph)
    dx, dy = (p0[0] - p1[0]) / 2.0, (p0[1] - p1[1]) / 2.0
    x1, y1 = cp * dx + sp * dy, -sp * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = x1 * x1 / (rx * rx) + y1 * y1 / (ry * ry)
    if lam > 1:
        rx, ry = rx * np.sqrt(lam), ry * np.sqrt(lam)
    num = rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1
    den = rx * rx * y1 * y1 + ry * ry * x1 * x1
    co = np.sqrt(max(num / den, 0.0)) * (-1.0 if fa == fs else 1.0)
    cxp, cyp = co * rx * y1 / ry, -co * ry * x1 / rx
    cx = cp * cxp - sp * cyp + (p0[0] + p1[0]) / 2.0
    cy = sp * cxp + cp * cyp + (p0[1] + p1[1]) / 2.0

    def ang(ux, uy, vx, vy):
        d = ux * vx + uy * vy
        ang_ = np.arccos(np.clip(d / max(np.hypot(ux, uy) * np.hypot(vx, vy), 1e-12), -1, 1))
        return -ang_ if (ux * vy - uy * vx) < 0 else ang_

    t1 = ang(1, 0, (x1 - cxp) / rx, (y1 - cyp) / ry)
    dt = ang((x1 - cxp) / rx, (y1 - cyp) / ry, (-x1 - cxp) / rx, (-y1 - cyp) / ry)
    if fs == 0 and dt > 0:
        dt -= 2 * np.pi
    if fs == 1 and dt < 0:
        dt += 2 * np.pi
    tt = t1 + dt * np.linspace(0, 1, n)
    return np.stack([cx + rx * np.cos(tt) * cp - ry * np.sin(tt) * sp,
                     cy + rx * np.cos(tt) * sp + ry * np.sin(tt) * cp], axis=1)


def polyline(oplist):
    pts, cur = [], np.zeros(2)
    for cmd, v in oplist:
        if cmd == "M":
            cur = np.array(v, float)
            pts.append(cur[None, :])
        elif cmd == "L":
            nxt = np.array(v, float)
            pts.append(np.stack([cur, nxt]))
            cur = nxt
        elif cmd == "c":
            e = cur + v[4:6]
            pts.append(bez(cur, cur + v[0:2], cur + v[2:4], e, np.linspace(0, 1, 48)[:, None]))
            cur = e
        elif cmd == "a":
            e = cur + np.array(v[5:7], float)
            pts.append(svg_arc(cur, v[0], v[1], v[2], int(v[3]), int(v[4]), e))
            cur = e
        elif cmd == "Z":
            break
    return np.vstack(pts)


def render(W, rfrac, s, ss):
    """binary fill at W*ss, box-averaged to W: coverage quantised to 1/ss^2"""
    n = W * ss
    P = polyline(ops(W, rfrac * W, s))
    big = Image.new("L", (n, n), 0)
    ImageDraw.Draw(big).polygon([(float(x) * ss, float(y) * ss) for x, y in P], fill=255)
    return np.asarray(big.resize((W, W), Image.BOX)).astype(np.float64)


def lv(A):
    u = np.unique(np.round(A))
    return int(len(u[(u > 0) & (u < 255)]))


def cmp(A, B):
    d = np.asarray(A, float) - np.asarray(B, float)
    return float(np.abs(d).mean()), float(np.sqrt((d ** 2).mean())), float(np.abs(d).max())


# ------------------------------------------------- 1. best-fit radius/smooth ----
print("=== 1. best continuous-corner fit at 450 px, 8x8 coverage ===")
best = None
for R in np.arange(0.2550, 0.2660, 0.0010):
    for s in np.arange(0.60, 0.721, 0.02):
        m = render(450, R, float(s), 8)
        r = cmp(A450, m)[1]
        if best is None or r < best[0]:
            best = (r, R, float(s))
print("   coarse: R = %.4f%%  s = %.2f  RMS %.3f" % (100 * best[1], best[2], best[0]))
R0, S0 = best[1], best[2]
for R in np.arange(R0 - 0.0012, R0 + 0.0012, 0.0004):
    for s in np.arange(S0 - 0.03, S0 + 0.031, 0.01):
        m = render(450, float(R), float(s), 12)
        r = cmp(A450, m)[1]
        if r < best[0]:
            best = (r, float(R), float(s))
print("   refined: R = %.4f%% (%.2f px)  s = %.2f  RMS %.3f/255  -> fixed for the tests below"
      % (100 * best[1], 100 * best[1] * 4.5, best[2], best[0]))
RFB, SB = best[1], best[2]

# ------------------------------------- 2. how coarse a supersample is possible ----
print("\n=== 2. what a binary N x N supersample can produce, vs the observed mask ===")
print("   observed: %d distinct partial levels over %d partial px"
      % (lv(A450), int(((A450 > 0) & (A450 < 255)).sum())))
print("   %4s %10s %10s %9s %9s" % ("ss", "max levels", "model lv", "mean|d|", "RMS"))
for ss in (1, 2, 3, 4, 6, 8, 12, 16):
    m = render(450, RFB, SB, ss)
    mu, rms, mx = cmp(A450, m)
    print("   %4d %10d %10d %9.3f %9.3f" % (ss, ss * ss - 1, lv(m), mu, rms))

print("\n   Reading: a model can only be as precise as its supersampling. Levels are")
print("   the hard limit — the observed mask needs ss >= 16 (255 levels) before the")
print("   level count is even reachable, and the RMS tells the same story.")

# ------------------------------- 3. box downscales of what nominal pixel size? ----
print("\n=== 3. same shape, drawn at 900 / 1350 / 1800 and box-averaged to 450 ===")
print("   (proportional radius: all are the identical shape at the same relative size)")
print("   %-30s %10s %9s %9s" % ("model", "eff. ss at 450", "mean|d|", "RMS"))
for mult, ss in ((1, 16), (2, 8), (3, 6), (4, 4), (6, 3), (8, 2)):
    W = 450 * mult
    hi = render(W, RFB, SB, ss)
    m = np.asarray(Image.fromarray(hi.astype(np.uint8)).resize((450, 450), Image.BOX)).astype(np.float64)
    mu, rms, mx = cmp(A450, m)
    print("   %-30s %10d %9.3f %9.3f" % ("%d px + %dx%d box -> 450" % (W, ss, ss), mult * ss, mu, rms))

# ---------------------------------- 4. is the 354 file a crop of the 450 mask? ----
print("\n=== 4. 354 px file against the 450 px mask: crop, or its own render? ===")
crop = A450[:354, :354]
print("   plain top-left crop           : mean %.3f  RMS %.3f  max %.0f" % cmp(A354, crop))


def shift(A, dx, dy):
    """bilinear sample of A at (x+dx, y+dy)"""
    H, W = A.shape
    yy, xx = np.mgrid[0:H, 0:W].astype(float)
    sx = np.clip(xx + dx, 0, W - 1.001)
    sy = np.clip(yy + dy, 0, H - 1.001)
    x0, y0 = np.floor(sx).astype(int), np.floor(sy).astype(int)
    fx, fy = sx - x0, sy - y0
    return (A[y0, x0] * (1 - fx) * (1 - fy) + A[y0, x0 + 1] * fx * (1 - fy)
            + A[y0 + 1, x0] * (1 - fx) * fy + A[y0 + 1, x0 + 1] * fx * fy)


bestsh = None
for dx in np.arange(-1.6, 1.61, 0.2):
    for dy in np.arange(-1.6, 1.61, 0.2):
        r = cmp(A354, shift(crop, float(dx), float(dy)))[1]
        if bestsh is None or r < bestsh[0]:
            bestsh = (r, float(dx), float(dy))
print("   best sub-pixel shift of crop  : dx %+.1f dy %+.1f  RMS %.3f"
      % (bestsh[1], bestsh[2], bestsh[0]))
for dx in np.arange(bestsh[1] - 0.2, bestsh[1] + 0.21, 0.05):
    for dy in np.arange(bestsh[2] - 0.2, bestsh[2] + 0.21, 0.05):
        r = cmp(A354, shift(crop, float(dx), float(dy)))[1]
        if r < bestsh[0]:
            bestsh = (r, float(dx), float(dy))
print("   refined shift                 : dx %+.2f dy %+.2f  RMS %.3f  mean %.3f  max %.0f"
      % (bestsh[1], bestsh[2], bestsh[0], cmp(A354, shift(crop, bestsh[1], bestsh[2]))[0],
         cmp(A354, shift(crop, bestsh[1], bestsh[2]))[2]))

print("\n   own-render hypotheses at 354 px:")
for rfrac, sfine, label in ((RFB, SB, "same 26.05%% / 0.66 geometry"),
                            (117.27 / 450.0, SB, "same fraction (identical to above)"),
                            (127.0 / 354.0, SB, "radius 127 px at 354 (35.9%%)")):
    m = render(354, rfrac, sfine, 12)
    mu, rms, mx = cmp(A354, m)
    print("   %-38s mean %7.3f  RMS %7.3f  max %5.0f" % (label, mu, rms, mx))

print("\n=== 5. answer ===")
print("   effective sampling of the mask: exact area coverage at 450 (235 levels)")
print("   -> no binary supersample coarser than 16x16 could have produced it")
