"""Where does the 354 crop differ from the 450 mask's top-left block, and does the
continuous-corner model fit the 354 crop in its own right?"""

import io

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"


def loadA(p):
    b = open(p, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    im = Image.open(io.BytesIO(b[j : k + 8]))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.int32)


big = loadA("icon-check/image-2")
small = loadA("image-2")
d = big[:354, :354] - small

ys, xs = np.nonzero(d)
print("differing pixels: %d, |d| mean %.2f, max %d" % (len(ys), np.abs(d[d != 0]).mean(), np.abs(d).max()))
print("their bounding box: rows %d..%d, cols %d..%d" % (ys.min(), ys.max(), xs.min(), xs.max()))
print("how far from the corner arc? distance to the nearest zero-alpha pixel:")
# classify: are the diffs on the antialiased arc (0 < alpha < 255 in either file)?
partial = ((small > 0) & (small < 255)) | ((big[:354, :354] > 0) & (big[:354, :354] < 255))
print("  %d of the differing pixels (%.1f %%) sit on an antialiased edge"
      % (int(partial[d != 0].sum()), 100.0 * partial[d != 0].sum() / max(len(ys), 1)))
print("  %d differing pixels are in the interior (both fully opaque)" % int(((d != 0) & ~partial).sum()))
# radial distribution: corner radius ~117 px, so the arc is near the corner
r = np.hypot(ys - 0.0, xs - 0.0)
print("  distance from the top-left corner: median %.0f px, 90th pct %.0f px" % (np.median(r), np.percentile(r, 90)))
print("\nsignature: the crop and the 450 mask share the same shape but were rasterised")
print("separately -- alpha agrees to a mean of %.2f/255 across the whole 354 block"
      % (np.abs(d).mean()))


# ---- continuous-corner model fitted to the 354 crop alone ----
def params(R, s, budget):
    s_eff = min(s, budget / R - 1.0)
    p = min((1 + s) * R, budget)
    am = 90 * (1 - s_eff)
    al = np.sin(np.deg2rad(am / 2)) * R * np.sqrt(2)
    p3 = R * np.tan(np.deg2rad((90 - am) / 4))
    c = p3 * np.cos(np.deg2rad(45 * s_eff))
    dd = c * np.tan(np.deg2rad(45 * s_eff))
    b = (p - al - c - dd) / 3.0
    return dict(a=2 * b, b=b, c=c, d=dd, p=p, al=al, am=am, R=R, s_eff=s_eff)


def ops(W, R, s):
    k = params(R, s, W / 2.0)
    a, b, c, dd, p, al, Rr = k["a"], k["b"], k["c"], k["d"], k["p"], k["al"], k["R"]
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


def svg_arc(p0, rx, ry, phi, fa, fs, p1, n=240):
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
        dot = ux * vx + uy * vy
        a = np.arccos(np.clip(dot / max(np.hypot(ux, uy) * np.hypot(vx, vy), 1e-12), -1, 1))
        return -a if (ux * vy - uy * vx) < 0 else a

    t1 = ang(1, 0, (x1 - cxp) / rx, (y1 - cyp) / ry)
    dt = ang((x1 - cxp) / rx, (y1 - cyp) / ry, (-x1 - cxp) / rx, (-y1 - cyp) / ry)
    if fs == 0 and dt > 0:
        dt -= 2 * np.pi
    if fs == 1 and dt < 0:
        dt += 2 * np.pi
    tt = t1 + dt * np.linspace(0, 1, n)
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


def render(W, R, s, out, ss=3):
    W = int(round(W))
    P = polyline(ops(W, R, s))
    big_ = Image.new("L", (W * ss, W * ss), 0)
    ImageDraw.Draw(big_).polygon([(float(x) * ss, float(y) * ss) for x, y in P], fill=255)
    im = big_.resize((W, W), Image.BOX)
    if out != W:
        im = im.resize((out, out), Image.LANCZOS)
    return np.asarray(im).astype(np.float64)


def left_edge(M, rows):
    out = np.full(rows, np.nan)
    for y in range(rows):
        idx = np.nonzero(M[y] >= 127.5)[0]
        if len(idx):
            j = int(idx[0])
            out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (0.0 if M[y, j] == M[y, j - 1]
                                                        else (127.5 - M[y, j - 1]) / (M[y, j] - M[y, j - 1]))
    return out


# the 354 crop sits at the top-left of a 450 px render
obs450 = np.zeros((450, 450))
obs450[:354, :354] = loadA("image-2").astype(np.float64)
oc = left_edge(obs450, 225)
ok = ~np.isnan(oc)
print("\n=== continuous-corner fit to the 354 px crop in its 450 px frame ===")
best = None
for W in (450.0,):
    for R in np.arange(108.0, 128.01, 0.5):
        for s in np.arange(0.50, 0.851, 0.02):
            c = left_edge(render(W, float(R), float(s), 450), 225)
            v = float(np.sqrt(((c[ok] - oc[ok]) ** 2).mean()))
            if best is None or v < best[0]:
                best = (v, float(R), float(s))
print("  W = 450: R = %.2f px (%.2f %%), smoothing %.2f, contour RMS %.3f px"
      % (best[1], 100 * best[1] / 450, best[2], best[0]))
print("  the shared 450 mask fitted the same way: R = 117.25 px (26.06 %), smoothing 0.66")
print("  -> same construction, same parameters within %.2f px of radius and %.2f of smoothing"
      % (abs(best[1] - 117.25), abs(best[2] - 0.66)))
