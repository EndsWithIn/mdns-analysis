"""Corner geometry, fitted on the real contour and validated over the FULL domain.

The previous fit compared only rows where both the mask and the model had a 50 %
crossing, which silently discarded the rows where they disagree most. This one:

  * takes the observed left-edge 50 % contour over every row of the top-left corner,
  * builds the model's top-left corner curve analytically (no rasterising),
  * compares on ALL rows, counting a missing/extra crossing as the x it is at.

Then a wide sweep of the continuous-corner parameters, because the mask's own
top-edge opaque span fixes where the corner meets the edge: that is p = (1 + s) * R.
"""

import numpy as np
from PIL import Image

A450 = np.asarray(Image.open("icon-check/root/aeg-ecohome-app-icon.png").convert("RGBA"))[:, :, 3].astype(float)
A354 = np.asarray(Image.open("image-2.png").convert("RGBA"))[:, :, 3].astype(float)


# ------------------------------------------------------------- observations ----
def obs_profile(A, rows):
    """first x where alpha crosses 127.5, per row, interpolated; 0 once the edge is reached"""
    out = np.zeros(rows)
    for y in range(rows):
        row = A[y]
        idx = np.nonzero(row >= 127.5)[0]
        if len(idx) == 0:
            out[y] = np.nan
            continue
        j = int(idx[0])
        if j == 0:
            out[y] = 0.0
        else:
            a, b = row[j - 1], row[j]
            out[y] = (j - 1) + 0.5 + ((127.5 - a) / (b - a) if b != a else 0.0)
    return out


def edge_span(A):
    """where the straight edge begins: first row (from the top) whose column 0 is opaque"""
    col = A[:, 0]
    idx = np.nonzero(col >= 127.5)[0]
    return int(idx[0]) if len(idx) else -1


# --------------------------------------------------------- model TL corner ----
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


def tl_ops(W, R, s):
    """just the top-left corner: three segments from (0, p) to (p, 0)"""
    k = params(R, s, W / 2.0)
    a, b, c, dd, p, al, Rr = k["a"], k["b"], k["c"], k["d"], k["p"], k["al"], k["R"]
    return p, [("c", [0, -a, 0, -(a + b), dd, -(a + b + c)]),
               ("a", [Rr, Rr, 0, 0, 1, al, -al]),
               ("c", [c, -dd, b + c, -dd, a + b + c, -dd])]


def bez(pp0, pp1, pp2, pp3, t):
    mt = 1 - t
    return (mt ** 3) * pp0 + 3 * (mt ** 2) * t * pp1 + 3 * mt * (t ** 2) * pp2 + (t ** 3) * pp3


def svg_arc(p0, rx, ry, phi, fa, fs, p1, n=90):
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
        av = np.arccos(np.clip(d / max(np.hypot(ux, uy) * np.hypot(vx, vy), 1e-12), -1, 1))
        return -av if (ux * vy - uy * vx) < 0 else av

    t1 = ang(1, 0, (x1 - cxp) / rx, (y1 - cyp) / ry)
    dt = ang((x1 - cxp) / rx, (y1 - cyp) / ry, (-x1 - cxp) / rx, (-y1 - cyp) / ry)
    if fs == 0 and dt > 0:
        dt -= 2 * np.pi
    if fs == 1 and dt < 0:
        dt += 2 * np.pi
    tt = t1 + dt * np.linspace(0, 1, n)
    return np.stack([cx + rx * np.cos(tt) * cp - ry * np.sin(tt) * sp,
                     cy + rx * np.cos(tt) * sp + ry * np.sin(tt) * cp], axis=1)


def model_profile(W, R, s, rows):
    p, segs = tl_ops(W, R, s)
    cur = np.array([0.0, p])
    xs, ys = [0.0], [p]
    for cmd, v in segs:
        if cmd == "c":
            e = cur + v[4:6]
            t = np.linspace(0, 1, 90)[:, None]
            pts = bez(cur, cur + v[0:2], cur + v[2:4], e, t)
            cur = e
        else:
            e = cur + np.array(v[5:7], float)
            pts = svg_arc(cur, v[0], v[1], v[2], int(v[3]), int(v[4]), e)
            cur = e
        xs.extend(pts[:, 0].tolist())
        ys.extend(pts[:, 1].tolist())
    xs, ys = np.array(xs), np.array(ys)
    order = np.argsort(ys)
    xs, ys = xs[order], ys[order]
    yy = np.arange(rows) + 0.5
    out = np.interp(yy, ys, xs)
    out[yy >= p] = 0.0
    return out, p


def rms(obs, mod):
    d = obs - mod
    return float(np.sqrt((d ** 2).mean())), float(np.abs(d).max())


print("=== where the mask's corner meets the straight edge (p, from the data) ===")
for name, A in (("450", A450), ("354", A354)):
    size = A.shape[0]
    p = edge_span(A)
    print("   %s px: column 0 opaque from row %d -> p = %d px (%.2f %% of the side)"
          % (name, p, p, 100.0 * p / size))

ROWS = 225
o450 = obs_profile(A450, ROWS)
print("\n   observed 450 left-edge contour, rows 0..14: %s"
      % ", ".join("%.1f" % v for v in o450[:15]))

print("\n=== continuous corner, fitted on the full domain (225 rows, no row dropped) ===")
best = None
for R in np.arange(40.0, 145.0, 2.0):
    for s in np.arange(0.0, 1.001, 0.05):
        if R >= 225:
            continue
        mod, p = model_profile(450, float(R), float(s), ROWS)
        r, mx = rms(o450, mod)
        if best is None or r < best[0]:
            best = (r, float(R), float(s), p, mx)
print("   coarse best: R = %.1f px  s = %.2f  ->  p = %.1f px  RMS %.3f px"
      % (best[1], best[2], best[3], best[0]))
R0, S0 = best[1], best[2]
for R in np.arange(R0 - 2.0, R0 + 2.01, 0.5):
    for s in np.arange(max(0.0, S0 - 0.05), min(1.0, S0 + 0.05) + 1e-9, 0.01):
        mod, p = model_profile(450, float(R), float(s), ROWS)
        r, mx = rms(o450, mod)
        if r < best[0]:
            best = (r, float(R), float(s), p, mx)
print("   refined best: R = %.2f px (%.2f %%)  s = %.2f  ->  p = %.1f px  RMS %.3f px  max %.1f px"
      % (best[1], 100 * best[1] / 450, best[2], best[3], best[0], best[4]))

print("\n=== the report's earlier figure, tested the same way ===")
for R, s in ((117.27, 0.66), (117.2, 0.65), (best[1], best[2])):
    mod, p = model_profile(450, R, s, ROWS)
    r, mx = rms(o450, mod)
    print("   R = %6.2f px (%.2f %%)  s = %.2f  p = %.1f  ->  RMS %7.3f px  max %6.1f px"
          % (R, 100 * R / 450, s, p, r, mx))

print("\n=== other named constructions, same full-domain test ===")


def circle_profile(r, rows):
    yy = np.arange(rows) + 0.5
    inner = np.clip(r - yy, 0.0, r)
    out = np.where(yy < r, r - np.sqrt(np.maximum(r * r - inner ** 2, 0.0)), 0.0)
    return out


def superellipse_profile(n, A_, rows):
    yy = np.arange(rows) + 0.5
    out = np.zeros(rows)
    ok = yy < A_
    out[ok] = A_ * (1.0 - (yy[ok] / A_) ** n) ** (1.0 / n)
    # superellipse: at y=A_ x=0, so shift to the corner's own frame
    out[ok] = np.minimum(out[ok], A_)
    return np.maximum(out, 0.0)


cands = []
for r in np.arange(100.0, 160.0, 0.5):
    cands.append(("circle r = %.1f px (%.2f %%)" % (r, 100 * r / 450),
                  circle_profile(float(r), ROWS), rms(o450, circle_profile(float(r), ROWS))[0]))
b = min(cands, key=lambda z: z[2])
print("   %-38s RMS %7.3f px" % (b[0], b[2]))

sup = []
for n in np.arange(2.0, 9.0, 0.1):
    for A_ in np.arange(200.0, 240.0, 1.0):
        sup.append((n, A_, rms(o450, superellipse_profile(float(n), float(A_), ROWS))[0]))
sup.sort(key=lambda z: z[2])
n_, A_, r_ = sup[0]
print("   %-38s RMS %7.3f px" % ("superellipse n = %.1f, A = %.0f px" % (n_, A_), r_))

print("\n=== 354 px file, same fit ===")
ROWS2 = 177
o354 = obs_profile(A354, ROWS2)
best2 = None
for R in np.arange(40.0, 180.0, 2.0):
    for s in np.arange(0.0, 1.001, 0.05):
        if R >= 177:
            continue
        mod, p = model_profile(354, float(R), float(s), ROWS2)
        r, mx = rms(o354, mod)
        if best2 is None or r < best2[0]:
            best2 = (r, float(R), float(s), p, mx)
R1, S1 = best2[1], best2[2]
for R in np.arange(R1 - 2.0, R1 + 2.01, 0.5):
    for s in np.arange(max(0.0, S1 - 0.05), min(1.0, S1 + 0.05) + 1e-9, 0.01):
        mod, p = model_profile(354, float(R), float(s), ROWS2)
        r, mx = rms(o354, mod)
        if r < best2[0]:
            best2 = (r, float(R), float(s), p, mx)
print("   best: R = %.2f px (%.2f %%)  s = %.2f  ->  p = %.1f px  RMS %.3f px  max %.1f px"
      % (best2[1], 100 * best2[1] / 354, best2[2], best2[3], best2[0], best2[4]))
print("   a proportional copy of the 450 mask at 354 would need R = %.2f px, p = %.2f px"
      % (best[1] * 354 / 450.0, best[3] * 354 / 450.0))
