"""The three distinct masks in the project, each fitted properly over the full domain.

Families tried for every mask: continuous corner (cubic-arc-cubic) and circular arc.
Reported: radius in px AND as % of the side, smoothing, and RMS in px. Fit is done on
the left-edge 50 % contour of the top-left corner over ALL rows of the quadrant, with a
missing crossing counted as the x it is at (0 once the straight edge is reached).
"""

import numpy as np
from PIL import Image

FILES = [
    ("450 cluster (13 files)", "icon-check/root/aeg-ecohome-app-icon.png"),
    ("354 Gemini view", "image-2.png"),
    ("1024 local icon", "icon-check/shared/oneoneone-app-icon-1024.png"),
]


# ------------------------------------------------------------ observations ----
def obs_profile(A, rows):
    out = np.full(rows, np.nan)
    for y in range(rows):
        row = A[y]
        idx = np.nonzero(row >= 127.5)[0]
        if len(idx) == 0:
            continue
        j = int(idx[0])
        if j == 0:
            out[y] = 0.0
        else:
            a, b = row[j - 1], row[j]
            out[y] = (j - 1) + 0.5 + ((127.5 - a) / (b - a) if b != a else 0.0)
    return out


# ------------------------------------------------------- continuous corner ----
def cc_params(R, s, budget):
    s_eff = min(s, budget / R - 1.0)
    p = min((1 + s) * R, budget)
    am = 90 * (1 - s_eff)
    al = np.sin(np.deg2rad(am / 2)) * R * np.sqrt(2)
    p3 = R * np.tan(np.deg2rad((90 - am) / 4))
    c = p3 * np.cos(np.deg2rad(45 * s_eff))
    dd = c * np.tan(np.deg2rad(45 * s_eff))
    b = (p - al - c - dd) / 3.0
    return dict(a=2 * b, b=b, c=c, d=dd, p=p, al=al, am=am, R=R, s_eff=s_eff)


def bez(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3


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


def cc_profile(W, R, s, rows):
    k = cc_params(R, s, W / 2.0)
    a, b, c, dd, p, al, Rr = k["a"], k["b"], k["c"], k["d"], k["p"], k["al"], k["R"]
    cur = np.array([0.0, p])
    segs = [("c", [0, -a, 0, -(a + b), dd, -(a + b + c)]),
            ("a", [Rr, Rr, 0, 0, 1, al, -al]),
            ("c", [c, -dd, b + c, -dd, a + b + c, -dd])]
    xs, ys = [0.0], [p]
    for cmd, v in segs:
        if cmd == "c":
            e = cur + v[4:6]
            pts = bez(cur, cur + v[0:2], cur + v[2:4], e, np.linspace(0, 1, 90)[:, None])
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
    return out


def rms_of(o, m):
    ok = np.isfinite(o)
    d = o[ok] - m[ok]
    return float(np.sqrt((d ** 2).mean())), float(np.abs(d).max())


def fit_cc(W, obs, rows):
    best = None
    for R in np.arange(W * 0.10, W * 0.46, W * 0.02):
        for s in np.arange(0.0, 1.001, 0.05):
            if R >= W / 2.0:
                continue
            r, mx = rms_of(obs, cc_profile(W, float(R), float(s), rows))
            if best is None or r < best[0]:
                best = (r, float(R), float(s), mx)
    R0, S0 = best[1], best[2]
    step = max(0.5, W * 0.002)
    for R in np.arange(R0 - 2 * step, R0 + 2.01 * step, step):
        for s in np.arange(max(0.0, S0 - 0.06), min(1.0, S0 + 0.06) + 1e-9, 0.01):
            if R >= W / 2.0:
                continue
            r, mx = rms_of(obs, cc_profile(W, float(R), float(s), rows))
            if r < best[0]:
                best = (r, float(R), float(s), mx)
    return best


def fit_circle(W, obs, rows):
    best = None
    for r in np.arange(W * 0.10, W * 0.46, W * 0.0025):
        yy = np.arange(rows) + 0.5
        inner = np.clip(r - yy, 0.0, r)
        m = np.where(yy < r, r - np.sqrt(np.maximum(r * r - inner ** 2, 0.0)), 0.0)
        v, mx = rms_of(obs, m)
        if best is None or v < best[0]:
            best = (v, float(r), mx)
    return best


print("%-24s %5s %8s %9s %9s %7s %8s %8s"
      % ("mask", "px", "levels", "cc R (px)", "cc R (%)", "s", "cc RMS", "circ RMS"))
results = {}
for label, path in FILES:
    A = np.asarray(Image.open(path).convert("RGBA"))[:, :, 3].astype(float)
    W = A.shape[0]
    rows = W // 2
    obs = obs_profile(A, rows)
    cc = fit_cc(W, obs, rows)
    ci = fit_circle(W, obs, rows)
    u = np.unique(A)
    results[label] = (W, cc, ci)
    print("%-24s %5d %8d %9.2f %9.3f %7.2f %8.3f %8.3f"
          % (label, W, len(u[(u > 0) & (u < 255)]), cc[1], 100 * cc[1] / W, cc[2], cc[0], ci[0]))

print("\n=== absolute radius vs proportional radius ===")
W450, cc450, _ = results["450 cluster (13 files)"]
W354, cc354, _ = results["354 Gemini view"]
print("   450 mask : R = %.2f px  (%.2f %% of 450)" % (cc450[1], 100 * cc450[1] / 450))
print("   354 file : R = %.2f px  (%.2f %% of 354)" % (cc354[1], 100 * cc354[1] / 354))
print("   proportional redraw of the 450 corner at 354 would need R = %.2f px"
      % (cc450[1] * 354 / 450.0))
print("   -> the 354 corner is %.0f px %s than a proportional copy would be"
      % (abs(cc354[1] - cc450[1] * 354 / 450.0),
         "larger" if cc354[1] > cc450[1] * 354 / 450.0 else "smaller"))
print("\n   constant px across sizes = one mask definition carried over;")
print("   constant %% would mean a fresh draw per size.")
