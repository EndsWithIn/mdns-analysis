"""Fit the true corner radius of each icon's alpha mask (arc fit, not span
arithmetic) and compare it with the Gemini image's own corner."""

import io
import os

import numpy as np
from PIL import Image

SRC = "icon-check"
SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    if j < 0:
        return None
    k = b.find(b"IEND", j)
    return b[j : k + 8] if k > 0 else None


def alpha(path):
    b = payload(open(path, "rb").read())
    if not b:
        return None
    try:
        im = Image.open(io.BytesIO(b))
        im.load()
    except Exception:
        return None
    a = np.asarray(im.convert("RGBA"))[:, :, 3].astype(int)
    return np.asarray(im.convert("RGBA")), a


def first_solid(v, th=250):
    idx = np.nonzero(v > th)[0]
    return int(idx[0]) if len(idx) else None


def arc_radius(a, rmax=250, tol=0.6):
    """Fit (x - r)^2 + (y - r)^2 = r^2 to the top-left boundary below row 0."""
    pts = []
    for y in range(1, rmax):
        x = first_solid(a[y])
        if x is None or x > rmax:
            break
        pts.append((x, y))
    if len(pts) < 8:
        return None, len(pts), None
    best = None
    for r in np.arange(20.0, 400.0, 0.05):
        resid = [abs(np.hypot(x + 0.0 - r, y + 0.0 - r) - r) for x, y in pts]
        m = float(np.mean(resid))
        if best is None or m < best[1]:
            best = (r, m)
    return best[0], len(pts), best[1]


def report(name, rgb, a):
    H, W = a.shape
    solid = a > 250
    r0 = first_solid(a[0])
    c0 = first_solid(a[:, 0])
    hasexp = bool(solid[int(H * 0.02) : int(H * 0.02) + 1, :].all())
    rfit, n, res = arc_radius(a)
    print(
        "%-46s %4dx%-4d row0first=%-4s col0first=%-4s TLarc r=%-6s (%d pts, mean res %s)  r/S=%s"
        % (
            name,
            W,
            H,
            r0,
            c0,
            ("%.2f" % rfit) if rfit else "-",
            n,
            ("%.2f" % res) if res is not None else "-",
            ("%.3f" % (rfit / W)) if rfit else "-",
        )
    )
    return rfit


print("=== the 450 px family (identical alpha mask) ===")
fam = None
for root, _d, files in os.walk(SRC):
    for f in sorted(files):
        p = os.path.join(root, f)
        got = alpha(p)
        if not got:
            continue
        rgb, a = got
        if a.shape == (450, 450):
            rf = report(os.path.relpath(p, SRC), rgb, a)
            fam = rf if fam is None else fam
        elif a.shape == (1024, 1024):
            report(os.path.relpath(p, SRC) + " [1024]", rgb, a)

print()
print("=== the supplied Gemini image ===")
_g, ga = alpha(os.path.join(SRC, "image-2"))
report("image-2 (-> image-2.png)", _g, ga)

print()
print("=== is the crop's arc the 450-family arc? ===")
_r, fa = alpha(os.path.join(SRC, "image-2"))
print("family r/S = %.4f   Gemini r (354 crop) = %.2f px" % (fam / 450.0, arc_radius(ga)[0]))

print()
print("alpha histogram of image-2.png (top 8 values, pixel counts):")
vals, cnts = np.unique(ga, return_counts=True)
for v, c in sorted(zip(vals.tolist(), cnts.tolist()), key=lambda t: -t[1])[:8]:
    print("   alpha %3d : %d px" % (v, c))
print("pixels with 0 < alpha < 255 (feathered edge):", int(((ga > 0) & (ga < 255)).sum()))
print("interior 10..344 alpha==0 pixels:", int((ga[10:345, 10:345] == 0).sum()))
