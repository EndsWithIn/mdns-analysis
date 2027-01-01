"""Same three corner families fitted to the official App Store artwork.

If the store's 1024 px artwork fits a plain circular corner, then a continuous-corner
fit on the 354 crop means the rounding was added by something other than the store
asset. If the store artwork fits the same continuous corner, the mask was simply
reused and scaled.
"""

import io

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def load(p):
    im = Image.open(io.BytesIO(payload(open(p, "rb").read())))
    im.load()
    return im.convert("RGBA")


def params(R, s, budget):
    s_eff = min(s, budget / R - 1.0)
    p = min((1 + s) * R, budget)
    am = 90 * (1 - s_eff)
    al = np.sin(np.deg2rad(am / 2)) * R * np.sqrt(2)
    p3p4 = R * np.tan(np.deg2rad((90 - am) / 4))
    c = p3p4 * np.cos(np.deg2rad(45 * s_eff))
    d = c * np.tan(np.deg2rad(45 * s_eff))
    b = (p - al - c - d) / 3.0
    return dict(a=2 * b, b=b, c=c, d=d, p=p, al=al, am=am, R=R, s_eff=s_eff)


def ops(W, R, s):
    k = params(R, s, W / 2.0)
    a, b, c, d, p, al, Rr = k["a"], k["b"], k["c"], k["d"], k["p"], k["al"], k["R"]
    return [("M", [W - p, 0.0]),
            ("c", [a, 0, a + b, 0, a + b + c, d]), ("a", [Rr, Rr, 0, 0, 1, al, al]),
            ("c", [d, c, d, b + c, d, a + b + c]), ("L", [W, W - p]),
            ("c", [0, a, 0, a + b, -d, a + b + c]), ("a", [Rr, Rr, 0, 0, 1, -al, al]),
            ("c", [-c, d, -(b + c), d, -(a + b + c), d]), ("L", [p, W]),
            ("c", [-a, 0, -(a + b), 0, -(a + b + c), -d]), ("a", [Rr, Rr, 0, 0, 1, -al, -al]),
            ("c", [-d, -c, -d, -(b + c), -d, -(a + b + c)]), ("L", [0, p]),
            ("c", [0, -a, 0, -(a + b), d, -(a + b + c)]), ("a", [Rr, Rr, 0, 0, 1, al, -al]),
            ("c", [c, -d, b + c, -d, a + b + c, -d]), ("Z", [])]


def bez(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3


def svg_arc(p0, rx, ry, phi_deg, fa, fs, p1, n=220):
    phi = np.deg2rad(phi_deg)
    cp, sp = np.cos(phi), np.sin(phi)
    dx, dy = (p0[0] - p1[0]) / 2.0, (p0[1] - p1[1]) / 2.0
    x1 = cp * dx + sp * dy
    y1 = -sp * dx + cp * dy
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
        dot = ux * vx + uy * vy
        a = np.arccos(np.clip(dot / max(np.hypot(ux, uy) * np.hypot(vx, vy), 1e-12), -1, 1))
        return -a if (ux * vy - uy * vx) < 0 else a

    th1 = ang(1, 0, (x1 - cxp) / rx, (y1 - cyp) / ry)
    dth = ang((x1 - cxp) / rx, (y1 - cyp) / ry, (-x1 - cxp) / rx, (-y1 - cyp) / ry)
    if fs == 0 and dth > 0:
        dth -= 2 * np.pi
    if fs == 1 and dth < 0:
        dth += 2 * np.pi
    tt = th1 + dth * np.linspace(0, 1, n)
    return np.stack([cx + rx * np.cos(tt) * cp - ry * np.sin(tt) * sp,
                     cy + rx * np.cos(tt) * sp + ry * np.sin(tt) * cp], axis=1)


def polyline(oplist, n=220):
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
            pts.append(bez(cur, cur + v[0:2], cur + v[2:4], e, np.linspace(0, 1, n)[:, None]))
            cur = e
        elif cmd == "a":
            e = cur + np.array(v[5:7], float)
            pts.append(svg_arc(cur, v[0], v[1], v[2], int(v[3]), int(v[4]), e, n))
            cur = e
        elif cmd == "Z":
            break
    return np.vstack(pts)


def raster_square(W, R, s, tile=None, ss=4):
    """rasterise a W x W continuous-corner square into a tile x tile canvas"""
    tile = tile or W
    P = polyline(ops(W, R, s))
    off = (tile - W) / 2.0
    im = Image.new("L", (tile * ss, tile * ss), 0)
    ImageDraw.Draw(im).polygon([((float(x) + off) * ss, (float(y) + off) * ss) for x, y in P], fill=255)
    return np.asarray(im.resize((tile, tile), Image.BOX)).astype(np.float64)


def contour_rows(A, th=127.5, rows=None):
    h, w = A.shape
    rows = rows or h
    out = np.full(rows, np.nan)
    for y in range(rows):
        idx = np.nonzero(A[y] >= th)[0]
        if not len(idx):
            continue
        j = int(idx[0])
        out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (0.0 if A[y, j] == A[y, j - 1]
                                                    else (th - A[y, j - 1]) / (A[y, j] - A[y, j - 1]))
    return out


def fit_three(name, A, S):
    """fit squircle / superellipse / circle to a square icon of side S, in % of side"""
    H = S // 2
    obs = contour_rows(A, rows=H)
    ok = ~np.isnan(obs)
    YY = np.arange(H) + 0.5

    bA = None
    for R in np.arange(0.14, 0.34, 0.004) * S:
        for s in np.arange(0.0, 1.001, 0.05):
            xb = contour_rows(raster_square(S, float(R), float(s), ss=2), rows=H)
            m = ok & ~np.isnan(xb)
            v = float(np.sqrt(((xb[m] - obs[m]) ** 2).mean()))
            if bA is None or v < bA[0]:
                bA = (v, float(R), float(s))
    v0, R0, s0 = bA
    for R in np.arange(R0 - 2.0, R0 + 2.01, 1.0):
        for s in np.arange(max(0.0, s0 - 0.03), min(1.0, s0 + 0.03) + 1e-9, 0.01):
            xb = contour_rows(raster_square(S, float(R), float(s), ss=3), rows=H)
            m = ok & ~np.isnan(xb)
            v = float(np.sqrt(((xb[m] - obs[m]) ** 2).mean()))
            if v < bA[0]:
                bA = (v, float(R), float(s))

    Y2 = YY - S / 2.0
    bSE = None
    for n in np.arange(3.2, 5.41, 0.02):
        for Aamp in np.arange(0.493 * S, 0.512 * S, 0.001 * S):
            t = np.clip(1.0 - (np.abs(Y2) / Aamp) ** n, 0.0, None)
            e = np.where(np.abs(Y2) < Aamp, S / 2.0 - Aamp * t ** (1.0 / n), 0.0)
            v = float(np.sqrt(((e[ok] - obs[ok]) ** 2).mean()))
            if bSE is None or v < bSE[0]:
                bSE = (v, Aamp, n)
    bCI = None
    for rr in np.arange(0.14, 0.34, 0.0005) * S:
        inner = np.clip(rr - YY, 0.0, rr)
        e = np.where(YY < rr, rr - np.sqrt(np.maximum(rr * rr - inner ** 2, 0.0)), 0.0)
        v = float(np.sqrt(((e[ok] - obs[ok]) ** 2).mean()))
        if bCI is None or v < bCI[0]:
            bCI = (v, rr)

    kA = params(bA[1], bA[2], S / 2.0)
    print("\n%s  (side %d px, %d corner rows)" % (name, S, int(ok.sum())))
    print("  continuous corner : RMS %6.3f px   R = %7.2f px (%.2f %% of side), smoothing %.2f%s"
          % (bA[0], bA[1], 100 * bA[1] / S, bA[2], "  [clamped to %.2f]" % kA["s_eff"] if kA["s_eff"] != bA[2] else ""))
    print("  superellipse      : RMS %6.3f px   n = %.2f, A = %.1f %%" % (bSE[0], bSE[2], 100 * bSE[1] / S))
    print("  circular corner   : RMS %6.3f px   r = %7.2f px (%.2f %% of side)" % (bCI[0], bCI[1], 100 * bCI[1] / S))
    win = min([("continuous corner", bA), ("superellipse", bSE), ("circle", bCI)], key=lambda z: z[1][0])
    print("  best: %s" % win[0])
    return dict(A=bA, SE=bSE, CI=bCI, win=win[0], obs=obs, S=S)


store = load("official-1024.png")
print("official 1024 artwork:", store.size, "mode RGBA, corner alpha TL =", store.getpixel((0, 0))[3])
r1024 = fit_three("App Store artwork", np.asarray(store)[:, :, 3].astype(np.float64), 1024)

crop = load("icon-check/image-2")
S = 450
print("\nsupplied 354 px crop (mask identified as the top-left corner of a 450 px render)")
# put the crop back in its 450 px square so the same measured side applies
A450 = np.zeros((450, 450))
A450[:354, :354] = np.asarray(crop)[:, :, 3].astype(np.float64)
rsup = fit_three("supplied render, assumed 450 px square", A450, 450)

print("\n=== verdict ===")
print("  store artwork : %s, R = %.2f %% of side, smoothing %.2f" %
      (r1024["win"], 100 * r1024["A"][1] / 1024, r1024["A"][2]))
print("  supplied      : %s, R = %.2f %% of side, smoothing %.2f" %
      (rsup["win"], 100 * rsup["A"][1] / 450, rsup["A"][2]))
print("  same family and same fractions -> the mask came from Apple's artwork, scaled and cropped")
print("  different family -> the rounding was drawn by the tool that produced the render")
