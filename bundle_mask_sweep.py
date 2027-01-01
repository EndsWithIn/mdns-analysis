"""Sweep the whole project for every image file and classify its mask.

Looks past the icon-check folder: bare binary files (ArchivedData blobs), .png, .jpg,
and inside .zip. For each, records size, whether it carries a mask, the alpha-plane
hash, and — for masked squares — the continuous-corner parameters, so masks made by
one pipeline can be grouped.

Also compares each group's mask to the 450 px reference mask by pixel difference,
which is what distinguishes "same masker, drawn again" from "literally the same file".
"""

import hashlib
import io
import os
import zipfile

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"
S = 450
REF = "icon-check/image-2"


# ---------------------------------------------------------------- geometry ----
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


def svg_arc(p0, rx, ry, phi, fa, fs, p1, n=200):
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


def polyline(oplist, n=200):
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
    big = Image.new("L", (W * ss, W * ss), 0)
    ImageDraw.Draw(big).polygon([(float(x) * ss, float(y) * ss) for x, y in P], fill=255)
    im = big.resize((W, W), Image.BOX)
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


def fit_corner(A, size):
    """fit the continuous-corner construction to an alpha mask; returns (RMS, R, s) in % of size"""
    H = size // 2
    oc = left_edge(A, H)
    ok = ~np.isnan(oc)
    if ok.sum() < H * 0.6:
        return None
    YY = np.arange(H) + 0.5
    # circle first, as a starting radius
    bc = None
    for r in np.arange(0.10, 0.36, 0.002) * size:
        inner = np.clip(r - YY, 0.0, r)
        e = np.where(YY < r, r - np.sqrt(np.maximum(r * r - inner ** 2, 0.0)), 0.0)
        v = float(np.sqrt(((e[ok] - oc[ok]) ** 2).mean()))
        if bc is None or v < bc[0]:
            bc = (v, r)
    best = None
    for R in np.arange(bc[1] * 0.85, bc[1] * 1.15, size * 0.004):
        for s in np.arange(0.4, 0.951, 0.02):
            if R >= size / 2.0:
                continue
            c = left_edge(render(size, float(R), float(s), size, ss=2), H)
            m = ok & ~np.isnan(c)
            v = float(np.sqrt(((c[m] - oc[m]) ** 2).mean()))
            if best is None or v < best[0]:
                best = (v, float(R), float(s))
    if best is None:
        return None
    R0, s0 = best[1], best[2]
    for R in np.arange(R0 - size * 0.006, R0 + size * 0.0061, size * 0.0015):
        for s in np.arange(max(0.0, s0 - 0.04), min(1.0, s0 + 0.04) + 1e-9, 0.01):
            c = left_edge(render(size, float(R), float(s), size, ss=3), H)
            m = ok & ~np.isnan(c)
            v = float(np.sqrt(((c[m] - oc[m]) ** 2).mean()))
            if v < best[0]:
                best = (v, float(R), float(s))
    return best


# ---------------------------------------------------------------- discovery ----
def png_payload(b):
    j = b.find(SIG)
    if j < 0:
        return None
    k = b.find(b"IEND", j)
    return b[j : k + 8] if k > 0 else None


def describe(name, blob, size_hint=None):
    p = png_payload(blob)
    if p is None:
        return None
    try:
        im = Image.open(io.BytesIO(p))
        im.load()
    except Exception:
        return None
    w, h = im.size
    RGBA = np.asarray(im.convert("RGBA"))
    A = RGBA[:, :, 3]
    out = dict(name=name, w=w, h=h, bytes=len(blob), fmt=im.format,
               alpha_hash=hashlib.sha1(A.tobytes()).hexdigest()[:10],
               masked=bool(A.min() < 250),
               partial=int(((A > 0) & (A < 255)).sum()),
               levels=int(len(np.unique(A))),
               area=float(A.mean() / 255.0),
               corners=(int(A[0, 0]), int(A[0, -1]), int(A[-1, 0]), int(A[-1, -1])),
               alpha=A)
    # is it the reference mask, exactly or in part?
    ref = describe.ref if hasattr(describe, "ref") else None
    return out


ref_alpha = np.asarray(Image.open(io.BytesIO(png_payload(open(REF, "rb").read()))).convert("RGBA"))[:, :, 3]
describe.ref = ref_alpha

found = []
skipped = []
for root, dirs, files in os.walk("."):
    dirs[:] = [d for d in dirs if d not in (".git", "node_modules", "__pycache__")]
    for f in sorted(files):
        p = os.path.join(root, f)
        try:
            blob = open(p, "rb").read()
        except Exception as e:
            skipped.append((p, str(e)))
            continue
        if f.lower().endswith(".zip"):
            try:
                with zipfile.ZipFile(io.BytesIO(blob)) as zf:
                    for n in zf.namelist():
                        d = describe(p + "::" + n, zf.read(n))
                        if d:
                            found.append(d)
            except Exception as e:
                skipped.append((p, "zip: %s" % e))
            continue
        if SIG in blob[:8192]:
            d = describe(p, blob)
            if d:
                found.append(d)
                continue
        if f.lower().endswith((".png", ".jpg", ".jpeg", ".heic", ".gif", ".tiff", ".bmp")):
            skipped.append((p, "image but no PNG payload"))
            continue

print("=== every PNG in the project: %d ===" % len(found))
print("  %-58s %5s %6s %8s %6s %6s %s" % ("file", "px", "alpha", "partial", "levels", "area", "hash"))
for d in sorted(found, key=lambda z: (-z["w"], z["name"])):
    print("  %-58s %5d %6s %8d %6d %6.4f %s"
          % (d["name"][:58], d["w"], "MASK" if d["masked"] else "full", d["partial"], d["levels"],
             d["area"], d["alpha_hash"]))

print("\n=== grouped by alpha hash ===")
groups = {}
for d in found:
    groups.setdefault(d["alpha_hash"], []).append(d)
for h, g in sorted(groups.items(), key=lambda z: (-len(z[1]), z[0])):
    print("  %s  %d file(s): %s" % (h, len(g), ", ".join(x["name"] for x in g[:6])
                                     + (" ..." if len(g) > 6 else "")))

print("\n=== masked squares, corner family fitted ===")
for d in found:
    if not d["masked"] or d["w"] != d["h"]:
        continue
    fit = fit_corner(d["alpha"].astype(np.float64), d["w"])
    if fit is None:
        print("  %-52s %4d px  (not a corner-mask square)" % (d["name"][:52], d["w"]))
        continue
    # pixel difference against the reference, when sizes allow a crop comparison
    ref = describe.ref
    if d["w"] <= S:
        blk = ref[:d["w"], :d["w"]].astype(int)
        dd = blk - d["alpha"].astype(int)
        cmp = "vs ref crop: mean|d| %.2f/255, differing %d px" % (np.abs(dd).mean(), int((dd != 0).sum()))
    else:
        cmp = "larger than the reference"
    print("  %-52s %4d px  R = %7.3f (%.2f %%)  s = %.2f  RMS %.3f px   %s"
          % (d["name"][:52], d["w"], fit[1], 100 * fit[1] / d["w"], fit[2], fit[0], cmp))

with open("bundle-mask-sweep.txt", "w") as f:
    for d in found:
        f.write("%s\t%d\t%d\t%s\t%d\t%d\t%.4f\n" % (d["name"], d["w"], d["h"], d["alpha_hash"],
                                                    d["partial"], d["levels"], d["area"]))
print("\nwrote bundle-mask-sweep.txt")
