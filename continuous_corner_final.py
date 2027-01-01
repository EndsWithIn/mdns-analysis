"""Final identification: the shared 450 px mask is a vector-editor continuous corner.

For each smoothing value the corner radius is re-fitted, so the well in smoothing is
not an artefact of holding R fixed. Rendered at 8x for the comparison sheet.

Reference construction (figma-squircle 1.1.0 / MartinRGB, after the Figma blog
"Desperately seeking squircles"): cubic -> arc of (90 (1-s)) deg -> cubic, with
p = (1+s) R control-point reach along each edge.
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


def svg_arc(p0, rx, ry, phi_deg, fa, fs, p1, n=260):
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


def polyline(oplist, n=260):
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


def render(W, R, s, out=S, ss=3):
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


obs = loadA("icon-check/shared/image-2")
oc = row_contour(obs)
ok = ~np.isnan(oc)

print("=== per-smoothing fit (radius re-fitted at each smoothing) ===")
print("   s     best R    R/side    RMS")
curve = []
for s in np.arange(0.0, 1.001, 0.05):
    b = None
    for R in np.arange(60.0, 200.01, 1.0):
        c = row_contour(render(S, float(R), float(s)))
        v = float(np.sqrt(((c[ok] - oc[ok]) ** 2).mean()))
        if b is None or v < b[0]:
            b = (v, float(R))
    for R in np.arange(b[1] - 2.0, b[1] + 2.01, 0.25):
        c = row_contour(render(S, float(R), float(s), ss=4))
        v = float(np.sqrt(((c[ok] - oc[ok]) ** 2).mean()))
        if v < b[0]:
            b = (v, float(R))
    curve.append((s, b[1], b[0]))
    print("  %.2f  %7.2f  %6.2f %%  %6.3f px" % (s, b[1], 100 * b[1] / S, b[0]))

bests = min(curve, key=lambda z: z[2])
print("\n  minimum: smoothing %.2f, R = %.2f px (%.2f %% of side), contour RMS %.3f px"
      % (bests[0], bests[1], 100 * bests[1] / S, bests[2]))

# refine around the minimum
fin = None
for s in np.arange(max(0.0, bests[0] - 0.06), min(1.0, bests[0] + 0.0601), 0.01):
    for R in np.arange(bests[1] - 1.0, bests[1] + 1.01, 0.25):
        c = row_contour(render(S, float(R), float(s), ss=4))
        v = float(np.sqrt(((c[ok] - oc[ok]) ** 2).mean()))
        if fin is None or v < fin[0]:
            fin = (v, float(R), float(s))
print("  refined: smoothing %.2f, R = %.2f px (%.2f %%), RMS %.3f px"
      % (fin[2], fin[1], 100 * fin[1] / S, fin[0]))
k = params(fin[1], fin[2], S / 2.0)
print("  p = %.1f px (%.1f %% of side), arc sweep %.1f deg, radius %.2f %% "
      % (k["p"], 100 * k["p"] / S, k["am"], 100 * fin[1] / S))

print("\n=== named constructions vs this mask ===")
YY = np.arange(S // 2) + 0.5
Y2 = YY - S / 2.0


def rms_of(e):
    return float(np.sqrt(((e[ok] - oc[ok]) ** 2).mean()))


def circle(r):
    inner = np.clip(r - YY, 0.0, r)
    return np.where(YY < r, r - np.sqrt(np.maximum(r * r - inner ** 2, 0.0)), 0.0)


def superellipse(A, n):
    t = np.clip(1.0 - (np.abs(Y2) / A) ** n, 0.0, None)
    return np.where(np.abs(Y2) < A, S / 2.0 - A * t ** (1.0 / n), 0.0)


bC = min(((rms_of(circle(rr)), rr) for rr in np.arange(80, 200, 0.05)))
bSE = min(((rms_of(superellipse(0.49 * S + dA, n)), 0.49 * S + dA, n)
           for n in np.arange(3.4, 5.61, 0.02) for dA in np.arange(0.0, 8.01, 0.25)))
iOSm = circle(0.2237 * S)
print("  Apple store artwork outline, circle r = 22.37 %%       RMS %6.3f px" % rms_of(iOSm))
print("  best plain circle, r = %.2f px (%.2f %%)              RMS %6.3f px" % (bC[1], 100 * bC[1] / S, bC[0]))
print("  best superellipse, n = %.2f, A = %.1f px              RMS %6.3f px" % (bSE[2], bSE[1], bSE[0]))
print("  Apple quintic squircle, n = 5, A = %.1f px            RMS %6.3f px" % (0.49 * S, rms_of(superellipse(0.5 * S, 5.0))))
print("  Figma-style continuous corner, s = %.2f, R = %.2f     RMS %6.3f px" % (fin[2], fin[1], fin[0]))

# ---------------- comparison sheet ----------------
Z = 8
cw = S // 2          # corner crop side, in source px
top = 40
panel = cw * Z
sheet = Image.new("RGB", (panel * 2 + 30, panel * 2 + top + 90), (24, 24, 28))
dr = ImageDraw.Draw(sheet)

mF = render(S, fin[1], fin[2], ss=4)
mC = np.zeros((S, S))
mC[:, :S] = 255
for yy in range(S // 2):
    x = circle(bC[1])[yy] if yy < len(circle(bC[1])) else 0
    mC[yy, : int(round(x))] = 0
    mC[S - 1 - yy, : int(round(x))] = 0
for yy in range(S // 2, S):
    pass
mC = np.where(np.arange(S)[:, None] < 1e9, mC, mC)
# circular mask, built properly
mC = np.full((S, S), 255.0)
for yy in range(S):
    col = circle(bC[1])
    xx = col[yy] if yy < len(col) else 0.0
    mC[yy, : int(np.floor(xx))] = 0
mSE = np.full((S, S), 255.0)
colSE = superellipse(bSE[1], bSE[2])
for yy in range(S):
    xx = colSE[yy] if yy < len(colSE) else 0.0
    mSE[yy, : int(np.floor(xx))] = 0

observed = Image.fromarray(obs.astype(np.uint8), "L")
panels = [("observed mask", observed), ("Figma-style continuous corner\ns = %.2f, R = %.1f px" % (fin[2], fin[1]),
                                         Image.fromarray(mF.astype(np.uint8), "L")),
          ("best circular corner\nr = %.1f px (%.2f %%)" % (bC[1], 100 * bC[1] / S),
           Image.fromarray(mC.astype(np.uint8), "L")),
          ("best superellipse\nn = %.2f, A = %.1f px" % (bSE[2], bSE[1]),
           Image.fromarray(mSE.astype(np.uint8), "L"))]
for i, (title, img) in enumerate(panels):
    cx = (i % 2) * (panel + 20) + 10
    cy = (i // 2) * (panel + 20) + top + 10
    crop = img.crop((0, 0, cw, cw)).resize((panel, panel), Image.NEAREST)
    sheet.paste(crop, (cx, cy))
    dr.rectangle([cx, cy, cx + panel - 1, cy + panel - 1], outline=(90, 90, 100))
    for li, line in enumerate(title.split("\n")):
        dr.text((cx + 6, cy + 6 + 14 * li), line, fill=(235, 235, 240))
dr.text((10, 12), "top-left corner at %dx, 450 px mask -- white = opaque" % Z, fill=(235, 235, 240))
sheet.save("continuous-corner-vs-observed.png")

np.savez("continuous-corner-fit.npz", circle=np.array([bC[1]]), se=np.array([bSE[1], bSE[2]]),
         figma=np.array([fin[1], fin[2]]), curve=np.array(curve))
print("\nsaved continuous-corner-vs-observed.png and continuous-corner-fit.npz")
