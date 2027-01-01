"""Final: identify the masker, and check the store artwork's own alpha.

1. alpha statistics of the App Store 1024 px artwork (is it masked at all?)
2. fine fit of the continuous-corner construction to the shared 450 px mask
3. render-size test: is the mask drawn at 450 px, or drawn smaller and upscaled?
4. the 354 px crop re-fitted in its true position
"""

import io

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"
S = 450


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


def svg_arc(p0, rx, ry, phi_deg, fa, fs, p1, n=240):
    phi = np.deg2rad(phi_deg)
    cp, sp = np.cos(phi), np.sin(phi)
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


def polyline(oplist, n=240):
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


def mask(W, R, s, out=S, ss=4):
    """W px continuous-corner square -> out px alpha mask (box-averaged, then resized)"""
    P = polyline(ops(W, R, s))
    big = Image.new("L", (W * ss, W * ss), 0)
    ImageDraw.Draw(big).polygon([(float(x) * ss, float(y) * ss) for x, y in P], fill=255)
    im = big.resize((W, W), Image.BOX)
    if out != W:
        im = im.resize((out, out), Image.LANCZOS)
    return np.asarray(im).astype(np.float64)


def row_contour(A, th=127.5):
    h, w = A.shape
    out = np.full(h // 2, np.nan)
    for y in range(h // 2):
        idx = np.nonzero(A[y] >= th)[0]
        if len(idx):
            j = int(idx[0])
            out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (0.0 if A[y, j] == A[y, j - 1]
                                                        else (th - A[y, j - 1]) / (A[y, j] - A[y, j - 1]))
    return out


# ---------------- 1. store artwork alpha ----------------
print("=== 1. the App Store 1024 px artwork's own alpha ===")
store = np.asarray(load("official-1024.png"))
sa = store[:, :, 3]
print("  size %dx%d, alpha min %d, max %d, distinct %d"
      % (store.shape[1], store.shape[0], sa.min(), sa.max(), len(np.unique(sa))))
print("  corner alphas TL %d TR %d BL %d BR %d"
      % (sa[0, 0], sa[0, -1], sa[-1, 0], sa[-1, -1]))
print("  pixels with alpha < 255: %d of %d (%.3f %%)"
      % (int((sa < 255).sum()), sa.size, 100.0 * (sa < 255).mean()))
print("  -> %s" % ("FULLY OPAQUE: the store PNG carries no rounded mask, iOS rounds it at display time"
                   if sa.min() == 255 else "partially transparent"))

# ---------------- 2. fine fit on the shared 450 mask ----------------
print("\n=== 2. fit on the shared 450 px mask ===")
shared = load("icon-check/shared/image-2")
obs = np.asarray(shared)[:, :, 3].astype(np.float64)
print("  %s, %dx%d, area %.4f, %d partial px, %d alpha levels"
      % ("icon-check/shared/image-2", shared.size[0], shared.size[1], obs.sum() / 255 / S / S,
         int(((obs > 0) & (obs < 255)).sum()), len(np.unique(obs))))
oc = row_contour(obs)
ok = ~np.isnan(oc)

best = None
for R in np.arange(105.0, 130.01, 1.0):
    for s in np.arange(0.40, 0.951, 0.01):
        c = row_contour(mask(S, float(R), float(s), ss=3))
        v = float(np.sqrt(((c[ok] - oc[ok]) ** 2).mean()))
        if best is None or v < best[0]:
            best = (v, float(R), float(s))
for R in np.arange(best[1] - 1.0, best[1] + 1.01, 0.2):
    for s in np.arange(best[2] - 0.02, best[2] + 0.0201, 0.005):
        c = row_contour(mask(S, float(R), float(s), ss=4))
        v = float(np.sqrt(((c[ok] - oc[ok]) ** 2).mean()))
        if v < best[0]:
            best = (v, float(R), float(s))
k = params(best[1], best[2], S / 2.0)
print("  continuous corner: R = %.2f px (%.2f %% of side), smoothing %.3f -> contour RMS %.3f px"
      % (best[1], 100 * best[1] / S, best[2], best[0]))
print("    p = (1+s)R = %.1f px, so the corner occupies %.1f %% of each side; arc only %.1f deg"
      % (k["p"], 100 * k["p"] / S, k["am"]))
print("  sensitivity: smoothing 0.60 -> RMS %.3f, 0.70 -> %.3f, 0.80 -> %.3f, 1.00 -> %.3f"
      % tuple(float(np.sqrt(((row_contour(mask(S, best[1], s, ss=3))[ok] - oc[ok]) ** 2).mean()))
              for s in (0.60, 0.70, 0.80, 1.00)))

# ---------------- 3. render-size test ----------------
print("\n=== 3. was the mask drawn at 450 px, or drawn smaller and upscaled? ===")
print("  render   mask RMS/255   contour RMS   partial px   alpha levels")
for N in (90, 100, 112, 128, 150, 225, 300, 450, 900):
    R = best[1] * N / S
    m = mask(N, R, best[2], out=S, ss=4)
    d = m - obs
    print("  %5d %13.3f %13.3f %12d %14d"
          % (N, float(np.sqrt((d * d).mean())), float(np.sqrt(((row_contour(m)[ok] - oc[ok]) ** 2).mean())),
             int(((m > 0) & (m < 255)).sum()), len(np.unique(np.round(m)))))

# ---------------- 4. the 354 crop ----------------
print("\n=== 4. the 354 px crop, in its true position in the 450 square ===")
crop = np.asarray(load("icon-check/image-2"))[:, :, 3].astype(np.float64)
print("  %dx%d, corner alphas TL %d TR %d BL %d BR %d"
      % (crop.shape[1], crop.shape[0], crop[0, 0], crop[0, -1], crop[-1, 0], crop[-1, -1]))
A450 = np.zeros((S, S))
A450[:crop.shape[0], :crop.shape[1]] = crop
c4 = row_contour(A450)
ok4 = ~np.isnan(c4)
m = mask(S, best[1], best[2], ss=4)
print("  fitted model vs crop contour: RMS %.3f px over %d rows" %
      (float(np.sqrt(((row_contour(m)[ok4] - c4[ok4]) ** 2).mean())), int(ok4.sum())))
print("  right edge mean alpha %.1f, bottom edge mean alpha %.1f (255 = still solid, so the crop cuts the shape)"
      % (crop[:, -1].mean(), crop[-1, :].mean()))

np.savez("masker-identification.npz", best=np.array(best))
print("\nsaved masker-identification.npz")
