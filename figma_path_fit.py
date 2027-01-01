"""Name the masker, take 3: the library's own SVG path, sampled by a spec-correct parser.

The path string is emitted with the same numbers figma-squircle 1.1.0 emits
(src/draw.ts, after MartinRGB/Figma_Squircles_Approximation, after the Figma blog
post "Desperately seeking squircles"):

    p  = (1 + s) * R,  clamped to the half-side
    am = 90 * (1 - s)
    al = sin(am/2) * R * sqrt(2)
    c  = R * tan((90 - am)/4) * cos(45 s) ,  d = c * tan(45 s)
    b  = (p - al - c - d)/3 ,  a = 2 b

corner (top-left, starting at (0, p)):
    c 0 -a   0 -(a+b)   d -(a+b+c)
    a R R 0 0 1  al -al
    c c -d   b+c -d   a+b+c -d

Arc sampling follows SVG 1.1 F.6.5, so sweep=1 is honoured in y-down coordinates.
Validation first: at s = 0 the shape must be a plain rounded rectangle whose corner
is exactly the analytic quarter circle of radius R.
"""

import io

import numpy as np
from PIL import Image, ImageDraw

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
        out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (0.0 if A[y, j] == A[y, j - 1]
                                                    else (th - A[y, j - 1]) / (A[y, j] - A[y, j - 1]))
    return out


def params(R, s, budget):
    s_eff = min(s, budget / R - 1.0) if R > 0 else 0.0
    p = min((1 + s) * R, budget)
    am = 90 * (1 - s_eff)
    al = np.sin(np.deg2rad(am / 2)) * R * np.sqrt(2)
    p3p4 = R * np.tan(np.deg2rad((90 - am) / 4))
    c = p3p4 * np.cos(np.deg2rad(45 * s_eff))
    d = c * np.tan(np.deg2rad(45 * s_eff))
    b = (p - al - c - d) / 3.0
    return dict(a=2 * b, b=b, c=c, d=d, p=p, R=R, al=al, am=am, s_eff=s_eff)


def ops(W, R, s):
    """the library's four corner blocks, as (command, numbers) in absolute form"""
    k = params(R, s, W / 2.0)
    a, b, c, d, p, al, Rr = k["a"], k["b"], k["c"], k["d"], k["p"], k["al"], k["R"]
    out = [("M", [W - p, 0.0])]
    # top-right
    out += [("c", [a, 0, a + b, 0, a + b + c, d]),
            ("a", [Rr, Rr, 0, 0, 1, al, al]),
            ("c", [d, c, d, b + c, d, a + b + c])]
    out += [("L", [W, W - p])]
    # bottom-right
    out += [("c", [0, a, 0, a + b, -d, a + b + c]),
            ("a", [Rr, Rr, 0, 0, 1, -al, al]),
            ("c", [-c, d, -(b + c), d, -(a + b + c), d])]
    out += [("L", [p, W])]
    # bottom-left
    out += [("c", [-a, 0, -(a + b), 0, -(a + b + c), -d]),
            ("a", [Rr, Rr, 0, 0, 1, -al, -al]),
            ("c", [-d, -c, -d, -(b + c), -d, -(a + b + c)])]
    out += [("L", [0, p])]
    # top-left
    out += [("c", [0, -a, 0, -(a + b), d, -(a + b + c)]),
            ("a", [Rr, Rr, 0, 0, 1, al, -al]),
            ("c", [c, -d, b + c, -d, a + b + c, -d])]
    out += [("Z", [])]
    return out


def bez(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3


def svg_arc(p0, rx, ry, phi_deg, fa, fs, p1, n=180):
    """SVG 1.1 F.6.5 endpoint -> centre parameterisation, returns the sampled arc"""
    phi = np.deg2rad(phi_deg)
    cp, sp = np.cos(phi), np.sin(phi)
    dx, dy = (p0[0] - p1[0]) / 2.0, (p0[1] - p1[1]) / 2.0
    x1 = cp * dx + sp * dy
    y1 = -sp * dx + cp * dy
    rx, ry = abs(rx), abs(ry)
    lam = x1 * x1 / (rx * rx) + y1 * y1 / (ry * ry)
    if lam > 1:
        sc = np.sqrt(lam)
        rx, ry = rx * sc, ry * sc
    num = rx * rx * ry * ry - rx * rx * y1 * y1 - ry * ry * x1 * x1
    den = rx * rx * y1 * y1 + ry * ry * x1 * x1
    co = np.sqrt(max(num / den, 0.0)) * (-1.0 if fa == fs else 1.0)
    cxp = co * rx * y1 / ry
    cyp = -co * ry * x1 / rx
    cx = cp * cxp - sp * cyp + (p0[0] + p1[0]) / 2.0
    cy = sp * cxp + cp * cyp + (p0[1] + p1[1]) / 2.0

    def ang(ux, uy, vx, vy):
        dot = ux * vx + uy * vy
        nrm = np.hypot(ux, uy) * np.hypot(vx, vy)
        a = np.arccos(np.clip(dot / max(nrm, 1e-12), -1, 1))
        return -a if (ux * vy - uy * vx) < 0 else a

    th1 = ang(1, 0, (x1 - cxp) / rx, (y1 - cyp) / ry)
    dth = ang((x1 - cxp) / rx, (y1 - cyp) / ry, (-x1 - cxp) / rx, (-y1 - cyp) / ry)
    if fs == 0 and dth > 0:
        dth -= 2 * np.pi
    if fs == 1 and dth < 0:
        dth += 2 * np.pi
    tt = th1 + dth * np.linspace(0, 1, n)
    x = cx + rx * np.cos(tt) * cp - ry * np.sin(tt) * sp
    y = cy + rx * np.cos(tt) * sp + ry * np.sin(tt) * cp
    return np.stack([x, y], axis=1)


def polyline(oplist, n=180):
    pts = []
    cur = np.zeros(2)
    for cmd, v in oplist:
        if cmd == "M":
            cur = np.array(v, dtype=float)
            pts.append(cur[None, :])
        elif cmd == "L":
            nxt = np.array(v, dtype=float)
            pts.append(np.stack([cur, nxt]))
            cur = nxt
        elif cmd == "c":
            c1 = cur + v[0:2]
            c2 = cur + v[2:4]
            e = cur + v[4:6]
            pts.append(bez(cur, c1, c2, e, np.linspace(0, 1, n)[:, None]))
            cur = e
        elif cmd == "a":
            e = cur + np.array(v[5:7], dtype=float)
            pts.append(svg_arc(cur, v[0], v[1], v[2], int(v[3]), int(v[4]), e, n))
            cur = e
        elif cmd == "Z":
            break
    return np.vstack(pts)


def raster(oplist, W, ss=4, tile=S):
    P = polyline(oplist)
    off = (tile - W) / 2.0
    im = Image.new("L", (tile * ss, tile * ss), 0)
    ImageDraw.Draw(im).polygon([((float(x) + off) * ss, (float(y) + off) * ss) for x, y in P], fill=255)
    return np.asarray(im.resize((tile, tile), Image.BOX)).astype(np.float64)


# ---- validation: s = 0 must be the analytic quarter circle ----
print("=== validation: at s = 0 the construction must be a plain rounded rectangle ===")
for R in (60.0, 100.0, 130.0):
    a = raster(ops(450, R, 0.0), 450, ss=8)
    xb = contour(a)
    inner = np.clip(R - YY, 0.0, R)
    circ = np.where(YY < R, R - np.sqrt(np.maximum(R * R - inner ** 2, 0.0)), 0.0)
    sel = YY < R - 1
    print("  R = %5.1f -> max deviation %.4f px, RMS %.4f px"
          % (R, np.abs(xb[sel] - circ[sel]).max(), float(np.sqrt(((xb[sel] - circ[sel]) ** 2).mean()))))
print("  (this also pins the corner radius convention: r = R, not 1.528 R)")

# ---------------- the fit -------------------------------------------------
obs = alpha_of("icon-check/image-2")
xbo = contour(obs)
ok = ~np.isnan(xbo)
Y2 = YY - S / 2.0


def rms_msk(a):
    d = a - obs
    return float(np.sqrt((d * d).mean()))


def rms_ctr(a):
    xb = contour(a)
    return float(np.sqrt(((xb[ok] - xbo[ok]) ** 2).mean()))


print("\n=== fit A: continuous corner, free R and s (shape = the tile) ===")
bestA = None
for R in np.arange(80.0, 200.01, 2.0):
    for s in np.arange(0.0, 1.001, 0.05):
        v = rms_ctr(raster(ops(S, float(R), float(s)), S, ss=2))
        if bestA is None or v < bestA[0]:
            bestA = (v, float(R), float(s))
for step_r, step_s in ((1.0, 0.02), (0.2, 0.005)):
    v0, R0, s0 = bestA
    for R in np.arange(R0 - 4 * step_r, R0 + 4.01 * step_r, step_r):
        for s in np.arange(max(0.0, s0 - 4 * step_s), min(1.0, s0 + 4 * step_s) + 1e-12, step_s):
            v = rms_ctr(raster(ops(S, float(R), float(s)), S, ss=2))
            if v < bestA[0]:
                bestA = (v, float(R), float(s))
kA = params(bestA[1], bestA[2], S / 2.0)
print("  RMS %.3f px at R = %.2f, s = %.3f  -> p = %.1f, flat run %.1f (observed %.1f), arc %.1f deg%s"
      % (bestA[0], bestA[1], bestA[2], kA["p"], S - 2 * kA["p"], S - 2 * xbo[0], kA["am"],
         ", smoothing clamped" if kA["s_eff"] != bestA[2] else ""))
aA = raster(ops(S, bestA[1], bestA[2]), S, ss=8)
print("  mask RMS %.3f/255, mean|da| %.3f/255" % (rms_msk(aA), float(np.abs(aA - obs).mean())))

print("\n=== fit B: same construction, shape allowed to exceed the tile (free W) ===")
bestB = None
for W in np.arange(442.0, 610.01, 6.0):
    for R in np.arange(90.0, 240.01, 4.0):
        if R > W / 2.0:
            continue
        for s in (0.0, 0.25, 0.5, 0.75, 1.0):
            a = raster(ops(W, float(R), float(s)), W, ss=2)
            d = a - obs
            v = float(np.sqrt((d * d).mean()))
            if bestB is None or v < bestB[0]:
                bestB = (v, W, float(R), float(s))
print("  coarse: mask RMS %.3f at W = %.0f, R = %.0f, s = %.2f" % bestB)
for step_w, step_r in ((2.0, 2.0), (0.5, 0.5)):
    v0, W0, R0, s0 = bestB
    for W in np.arange(W0 - 4 * step_w, W0 + 4.01 * step_w, step_w):
        for R in np.arange(R0 - 3 * step_r, R0 + 3.01 * step_r, step_r):
            if R > W / 2.0:
                continue
            for s in np.arange(max(0.0, s0 - 0.15), min(1.0, s0 + 0.15) + 1e-9, 0.05):
                a = raster(ops(W, float(R), float(s)), W, ss=4)
                d = a - obs
                v = float(np.sqrt((d * d).mean()))
                if v < bestB[0]:
                    bestB = (v, W, float(R), float(s))
kB = params(bestB[2], bestB[3], bestB[1] / 2.0)
print("  refined: mask RMS %.3f/255 at W = %.2f, R = %.2f, s = %.3f" % bestB)
print("  -> shape %.1f px, i.e. %.1f px wider than the tile; corner radius %.1f %% of the shape"
      % (bestB[1], bestB[1] - S, 100 * bestB[2] / bestB[1]))
aB = raster(ops(bestB[1], bestB[2], bestB[3]), bestB[1], ss=8)
print("  contour RMS %.3f px, mean|da| %.3f/255, area %.4f (observed %.4f)"
      % (rms_ctr(aB), float(np.abs(aB - obs).mean()), aB.sum() / 255 / S / S, obs.sum() / 255 / S / S))

print("\n=== the other families, same contour metric ===")


def se(A, n):
    t = np.clip(1.0 - (np.abs(Y2) / A) ** n, 0.0, None)
    return np.where(np.abs(Y2) < A, S / 2.0 - A * t ** (1.0 / n), 0.0)


bSE = None
for n in np.arange(3.4, 5.21, 0.01):
    for A in np.arange(223.0, 229.51, 0.05):
        v = float(np.sqrt(((se(A, n)[ok] - xbo[ok]) ** 2).mean()))
        if bSE is None or v < bSE[0]:
            bSE = (v, A, n)
bCI = None
for rr in np.arange(80.0, 170.0, 0.05):
    inner = np.clip(rr - YY, 0.0, rr)
    e = np.where(YY < rr, rr - np.sqrt(np.maximum(rr * rr - inner ** 2, 0.0)), 0.0)
    v = float(np.sqrt(((e[ok] - xbo[ok]) ** 2).mean()))
    if bCI is None or v < bCI[0]:
        bCI = (v, rr)

rows = [("continuous corner, shape = tile", bestA[0], "R = %.2f, s = %.3f" % (bestA[1], bestA[2])),
        ("continuous corner, oversize shape", rms_ctr(aB), "W = %.1f, R = %.2f, s = %.3f" % (bestB[1], bestB[2], bestB[3])),
        ("superellipse", bSE[0], "n = %.2f, A = %.2f" % (bSE[2], bSE[1])),
        ("circular corner", bCI[0], "r = %.2f (%.2f %%)" % (bCI[1], 100 * bCI[1] / S))]
print("  %-36s %s" % ("family", "50 % contour RMS"))
for name, v, par in sorted(rows, key=lambda z: z[1]):
    print("  %-36s %7.3f px   %s" % (name, v, par))

xc = contour(aA)
print("\n  row  observed   figma(fitA)   figma(fitB)")
for row in (0, 1, 2, 4, 8, 16, 32, 64, 96, 128, 140, 160, 200):
    print("  %4d %9.2f %12.2f %13.2f" % (row, xbo[row], xc[row], contour(aB)[row]))

