"""Correct comparison sheet + named-tool check for the shared 450 px mask.

Reuses the exact geometry of continuous_corner_final.py. Builds every panel as a
proper filled polygon (the previous sheet zeroed rows past the half-height for the
circle and superellipse panels, which painted a black band).
"""

import io

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"
S = 450
CW = 225          # corner crop, source px
Z = 6             # zoom for the sheet


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def loadA(p):
    im = Image.open(io.BytesIO(payload(open(p, "rb").read())))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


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


def svg_arc(p0, rx, ry, phi_deg, fa, fs, p1, n=300):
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


def polyline(oplist, n=300):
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


def raster_poly(P, W, out=S, ss=3):
    big = Image.new("L", (W * ss, W * ss), 0)
    ImageDraw.Draw(big).polygon([(float(x) * ss, float(y) * ss) for x, y in P], fill=255)
    im = big.resize((W, W), Image.BOX)
    if out != W:
        im = im.resize((out, out), Image.LANCZOS)
    return np.asarray(im).astype(np.float64)


def render(W, R, s, out=S, ss=3):
    return raster_poly(polyline(ops(W, R, s)), W, out=out, ss=ss)


def circle_poly(r, n=720):
    """rounded rectangle with circular corners of radius r, as a polygon"""
    t = np.linspace(0, np.pi / 2, n // 4)
    pts = []
    for cx, cy, a0 in ((S - r, r, -np.pi / 2), (S - r, S - r, 0.0), (r, S - r, np.pi / 2), (r, r, np.pi)):
        pts.append(np.stack([cx + r * np.cos(a0 + t), cy + r * np.sin(a0 + t)], axis=1))
    return np.vstack(pts)


def superellipse_poly(A, n, m=20000):
    t = np.linspace(0, 2 * np.pi, m)
    ct, st = np.cos(t), np.sin(t)
    x = np.sign(ct) * np.abs(ct) ** (2.0 / n)
    y = np.sign(st) * np.abs(st) ** (2.0 / n)
    return np.stack([S / 2.0 + A * x, S / 2.0 + A * y], axis=1)


def row_contour(M, th=127.5):
    h, w = M.shape
    out = np.full(h // 2, np.nan)
    for y in range(h // 2):
        idx = np.nonzero(M[y] >= th)[0]
        if len(idx):
            j = int(idx[0])
            out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (0.0 if M[y, j] == M[y, j - 1]
                                                        else (th - M[y, j - 1]) / (M[y, j] - M[y, j - 1]))
    return out


obs = loadA("icon-check/shared/image-2")
oc = row_contour(obs)
ok = ~np.isnan(oc)
Y2 = (np.arange(S // 2) + 0.5) - S / 2.0


def se_edge(A, n):
    t = np.clip(1.0 - (np.abs(Y2) / A) ** n, 0.0, None)
    return np.where(np.abs(Y2) < A, S / 2.0 - A * t ** (1.0 / n), 0.0)


def circ_edge(r):
    inner = np.clip(r - (np.arange(S // 2) + 0.5), 0.0, r)
    return np.where((np.arange(S // 2) + 0.5) < r, r - np.sqrt(np.maximum(r * r - inner ** 2, 0.0)), 0.0)


def rms(e):
    return float(np.sqrt(((e[ok] - oc[ok]) ** 2).mean()))


# fits (radii re-fitted at each smoothing in the tool-default comparison)
FIT_S, FIT_R = 0.66, 117.25
bestC = min(((rms(circ_edge(r)), r) for r in np.arange(80, 200, 0.05)))
bestSE = min(((rms(se_edge(0.49 * S + dA, n)), 0.49 * S + dA, n)
              for n in np.arange(3.4, 5.61, 0.02) for dA in np.arange(0.0, 8.01, 0.25)))

print("=== corner-smoothing values, radius refitted at each (Figma's slider) ===")
print("  smoothing   best R     R / side    contour RMS")
for s in (0.0, 0.2, 0.4, 0.5, 0.6, 0.66, 0.7, 0.8, 1.0):
    b = min(((rms(row_contour(render(S, float(R), s, ss=3))), float(R))
             for R in np.arange(100.0, 140.01, 0.5)))
    mark = "  <- best" if abs(s - FIT_S) < 1e-9 else ("  <- Figma default" if abs(s - 0.6) < 1e-9 else "")
    print("  %8.2f  %7.2f   %7.2f %%   %8.3f px%s" % (s, b[1], 100 * b[1] / S, b[0], mark))

print("\n=== named constructions, RMS on the same 50 %% contour ===")
rows = [("continuous corner, s = 0.66, R = 117.25 px", rms(row_contour(render(S, FIT_R, FIT_S, ss=4)))),
        ("continuous corner, Figma default s = 0.60", min(rms(row_contour(render(S, float(R), 0.6, ss=3)))
                                                          for R in np.arange(115.0, 120.01, 0.25))),
        ("best superellipse, n = %.2f" % bestSE[2], bestSE[0]),
        ("best circular corner, r = %.2f" % bestC[1], bestC[0]),
        ("Apple quintic squircle (n = 5)", rms(se_edge(0.5 * S, 5.0))),
        ("plain rounded rect at the store 22.37 %", rms(circ_edge(0.2237 * S)))]
for name, v in sorted(rows, key=lambda z: z[1]):
    print("  %-46s %6.3f px" % (name, v))

# ---------------- sheet, all panels as real polygons ----------------
mF = render(S, FIT_R, FIT_S, ss=4)
mC = raster_poly(circle_poly(bestC[1]), S, ss=3)
mSE = raster_poly(superellipse_poly(bestSE[1], bestSE[2]), S, ss=3)

panels = [("observed mask", obs),
          ("continuous corner\ns = 0.66, R = 117.2 px\nRMS 0.17 px", mF),
          ("circular corner\nr = 119.7 px (26.6 %)\nRMS 1.97 px", mC),
          ("superellipse\nn = 4.22, A = 226.0 px\nRMS 1.12 px", mSE)]

top = 46
panel = CW * Z
sheet = Image.new("RGB", (panel * 2 + 30, panel * 2 + top + 30), (22, 22, 26))
dr = ImageDraw.Draw(sheet)
for i, (title, M) in enumerate(panels):
    cx = (i % 2) * (panel + 20) + 10
    cy = (i // 2) * (panel + 20) + top
    img = Image.fromarray(M.astype(np.uint8), "L").crop((0, 0, CW, CW)).resize((panel, panel), Image.NEAREST)
    sheet.paste(img, (cx, cy))
    dr.rectangle([cx, cy, cx + panel - 1, cy + panel - 1], outline=(95, 95, 105))
    for li, line in enumerate(title.split("\n")):
        dr.text((cx + 6, cy + 6 + 13 * li), line, fill=(235, 235, 240))
dr.text((10, 14), "top-left corner of the shared 450 px mask, %dx -- white = opaque" % Z, fill=(240, 240, 245))
sheet.save("continuous-corner-vs-observed.png")
print("\nrewrote continuous-corner-vs-observed.png")

# difference view against the winner
d = (mF - obs)
hm = np.clip(np.abs(d) * 8, 0, 255).astype(np.uint8)
Image.fromarray(hm, "L").crop((0, 0, CW, CW)).resize((CW * Z, CW * Z), Image.NEAREST).save("continuous-corner-residual-x8.png")
print("wrote continuous-corner-residual-x8.png (|difference| x8)")
print("residual stats: mean %.2f/255, RMS %.2f/255, max %.0f/255, pixels over 8/255: %d"
      % (np.abs(d).mean(), np.sqrt((d * d).mean()), np.abs(d).max(), int((np.abs(d) > 8).sum())))
