"""One-page visual: the shared 117 px mask across all thirteen 450 px files,
with the 354 and 1024 files below as controls. ASCII-only text (the on-device
font has no glyphs for dashes/middots, which render as boxes).
"""

import hashlib
import io
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIG = b"\x89PNG\r\n\x1a\n"
GRID = 0.2237          # Apple app-icon grid corner, fraction of side
BLACK, GREY, RED, BLUE, GREEN = (17, 17, 17), (110, 110, 110), (214, 40, 40), (30, 90, 200), (20, 130, 80)


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8] if j >= 0 and k > 0 else None


# ------------------------------------------------------------ corner maths ----
def cc_params(R, s, W):
    budget = W / 2.0
    s_eff = min(s, budget / R - 1.0)
    p = min((1 + s) * R, budget)
    am = 90 * (1 - s_eff)
    al = np.sin(np.deg2rad(am / 2)) * R * np.sqrt(2)
    p3 = R * np.tan(np.deg2rad((90 - am) / 4))
    c = p3 * np.cos(np.deg2rad(45 * s_eff))
    dd = c * np.tan(np.deg2rad(45 * s_eff))
    b = (p - al - c - dd) / 3.0
    return dict(a=2 * b, b=b, c=c, d=dd, p=p, al=al, am=am, R=R)


def bez(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt ** 3) * p0 + 3 * (mt ** 2) * t * p1 + 3 * mt * (t ** 2) * p2 + (t ** 3) * p3


def svg_arc(p0, rx, ry, phi, fa, fs, p1, n=70):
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


def tl_curve(R, s, W):
    k = cc_params(R, s, W)
    a, b, c, dd, p, al, Rr = k["a"], k["b"], k["c"], k["d"], k["p"], k["al"], k["R"]
    cur = np.array([0.0, p])
    segs = [("c", [0, -a, 0, -(a + b), dd, -(a + b + c)]),
            ("a", [Rr, Rr, 0, 0, 1, al, -al]),
            ("c", [c, -dd, b + c, -dd, a + b + c, -dd])]
    pts = [np.array([[0.0, p]])]
    for cmd, v in segs:
        if cmd == "c":
            e = cur + v[4:6]
            pts.append(bez(cur, cur + v[0:2], cur + v[2:4], e, np.linspace(0, 1, 70)[:, None]))
            cur = e
        else:
            e = cur + np.array(v[5:7], float)
            pts.append(svg_arc(cur, v[0], v[1], v[2], int(v[3]), int(v[4]), e))
            cur = e
    return np.vstack(pts)


# ------------------------------------------------------------------- canvas ----
def font(sz, bold=False):
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else
              "/System/Library/Fonts/Supplemental/Arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            pass
    return ImageFont.load_default(size=sz)


F_T, F_H, F_S, F_L, F_BIG = font(46, True), font(24, True), font(20), font(17), font(30, True)


def fit_text(txt, fnt, maxw):
    if fnt.getlength(txt) <= maxw:
        return txt
    while txt and fnt.getlength(txt + "...") > maxw:
        txt = txt[:-1]
    return txt + "..."


def checker(T, sq=12):
    im = Image.new("RGB", (T, T), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for yy in range(0, T, sq):
        for xx in range(0, T, sq):
            if (xx // sq + yy // sq) % 2:
                d.rectangle([xx, yy, xx + sq - 1, yy + sq - 1], fill=(232, 232, 232))
    return im


def panel(rgba, T, box, curves):
    x0, y0, Z = box
    sub = rgba[y0:y0 + Z, x0:x0 + Z]
    rgb = Image.fromarray(sub[:, :, :3]).convert("RGB").resize((T, T), Image.LANCZOS)
    a = Image.fromarray(sub[:, :, 3]).resize((T, T), Image.LANCZOS)
    bg = checker(T)
    bg.paste(rgb, (0, 0), a)
    d = ImageDraw.Draw(bg)
    k = T / float(Z)
    for pts, col, w, dashed in curves:
        q = [(float(x) * k, float(y) * k) for x, y in pts]
        if dashed:
            for i in range(0, len(q) - 1, 7):
                d.line(q[i:i + 5], fill=col, width=w)
        else:
            d.line(q, fill=col, width=w)
    d.rectangle([0, 0, T - 1, T - 1], outline=(200, 200, 200))
    return bg


# ------------------------------------------------------------------ gather ----
files = []
for root, dirs, fs in os.walk("icon-check"):
    for f in sorted(fs):
        p = os.path.join(root, f)
        blob = open(p, "rb").read()
        pl = payload(blob)
        if not pl:
            continue
        try:
            im = Image.open(io.BytesIO(pl))
            im.load()
        except Exception:
            continue
        if im.size[0] != im.size[1]:
            continue
        rgba = np.asarray(im.convert("RGBA"))
        if rgba[:, :, 3].min() >= 250:
            continue
        files.append(dict(path=p, W=im.size[0], rgba=rgba,
                          ah=hashlib.sha1(rgba[:, :, 3].tobytes()).hexdigest()[:10],
                          rh=hashlib.sha1(rgba[:, :, :3].tobytes()).hexdigest()[:10]))

FIT = {450: (117.00, 0.62), 354: (118.94, 0.49), 1024: (229.38, 0.09)}
for d in files:
    d["R"], d["s"] = FIT[d["W"]]
    d["curve"] = tl_curve(d["R"], d["s"], d["W"])

group450 = sorted([d for d in files if d["W"] == 450], key=lambda z: (z["rh"], z["path"]))
d354 = [d for d in files if d["W"] == 354][0]
d1024 = [d for d in files if d["W"] == 1024][0]
n_pics = len({d["rh"] for d in group450})

# ------------------------------------------------------------------- layout ----
COLS, TW, GAP, M = 4, 340, 18, 44
PW = M * 2 + COLS * TW + (COLS - 1) * GAP
THUMB, ZOOM_T, ROW_H = 150, 168, 268
rows = (len(group450) + COLS - 1) // COLS
CTRL_T, CTRL_H = 300, 470
PH = 210 + rows * (ROW_H + GAP) + 96 + CTRL_H + 150

page = Image.new("RGB", (PW, PH), (255, 255, 255))
dr = ImageDraw.Draw(page)

dr.text((M, 40), "One mask, thirteen icons", font=F_T, fill=BLACK)
dr.text((M, 100), "All 450 px files carry a byte-identical alpha channel; corner radius "
                  "117.00 px (26.00% of the side)", font=F_S, fill=GREY)
dr.line([M, 146, PW - M, 146], fill=(210, 210, 210), width=2)
dr.text((M, 162), "left: the icon | right: top-left corner at 2.8x, with the fitted corner curve in red",
        font=F_L, fill=GREY)

y = 205
for i, d in enumerate(group450):
    cx = M + (i % COLS) * (TW + GAP)
    cy = y + (i // COLS) * (ROW_H + GAP)
    dr.rectangle([cx, cy, cx + TW, cy + ROW_H - 8], outline=(224, 224, 224))
    Z = int(round(d["R"] * 1.75))
    page.paste(panel(d["rgba"], THUMB, (0, 0, d["W"]), [(d["curve"], RED, 2, False)]), (cx + 9, cy + 9))
    page.paste(panel(d["rgba"], ZOOM_T, (0, 0, Z), [(d["curve"], RED, 2, False)]),
               (cx + TW - ZOOM_T - 9, cy + 9))
    dr.text((cx + 10, cy + THUMB + 22), fit_text(os.path.basename(d["path"]), F_L, TW - 24),
            font=F_L, fill=BLACK)
    dr.text((cx + 10, cy + THUMB + 42), "450 px | R %.2f px | alpha %s" % (d["R"], d["ah"]),
            font=F_L, fill=GREY)
    dr.text((cx + 10, cy + THUMB + 60), "R as % of side: 26.00", font=F_L, fill=GREY)

y2 = y + rows * (ROW_H + GAP) + 4
dr.line([M, y2, PW - M, y2], fill=(210, 210, 210), width=2)
dr.text((M, y2 + 16), "Controls: the same measurement where the file is not in the family",
        font=F_H, fill=BLACK)
dr.text((M, y2 + 48), "Red = fitted corner.   Blue = Apple's app-icon grid corner (22.37% of the side).",
        font=F_L, fill=GREY)
dr.text((M, y2 + 70), "Green dashed = what a proportional copy of the 450 corner would be at this size.",
        font=F_L, fill=GREY)

y3 = y2 + 100
CW = 372
for i, (d, label, extra) in enumerate((
        (group450[0], "450 px (family)", (tl_curve(GRID * 450, 0.6, 450), BLUE, 2, False)),
        (d354, "354 px Gemini view", (tl_curve(FIT[450][0] * 354 / 450.0, FIT[450][1], 354), GREEN, 2, True)),
        (d1024, "1024 px local icon", (tl_curve(GRID * 1024, 0.6, 1024), BLUE, 2, False)))):
    cx = M + i * (CW + 26)
    W = d["W"]
    dr.text((cx, y3), label, font=F_BIG, fill=BLACK)
    Z = int(round(d["R"] * 1.9))
    curves = [(d["curve"], RED, 3, False), extra]
    if i == 1:
        curves.append((tl_curve(GRID * W, 0.6, W), BLUE, 2, False))
    page.paste(panel(d["rgba"], CTRL_T, (0, 0, Z), curves), (cx, y3 + 44))
    dr.text((cx, y3 + 44 + CTRL_T + 14), "radius %.2f px = %.2f%% of side" % (d["R"], 100.0 * d["R"] / W),
            font=F_S, fill=BLACK)
    verdict = {0: "26.00% - Apple's grid is 22.37%",
               1: "33.60% - not proportional (would be 92.0 px)",
               2: "22.40% - matches Apple's grid"}[i]
    dr.text((cx, y3 + 44 + CTRL_T + 40), fit_text(verdict, F_L, CW - 8), font=F_L, fill=GREY)

y4 = y3 + 44 + CTRL_T + 92
dr.line([M, y4, PW - M, y4], fill=(210, 210, 210), width=2)
dr.text((M, y4 + 16), "%d distinct pictures share one alpha plane (4843c011fc): AEG EcoHome, "
                      "Cloudflare One Agent," % n_pics, font=F_S, fill=BLACK)
dr.text((M, y4 + 44), "1.1.1.1, Shortcuts, Tailscale, Spectrum and Vision Pro. A store pipeline "
                      "masks each icon", font=F_S, fill=BLACK)
dr.text((M, y4 + 72), "it renders; a local utility applies one fixed mask definition and did.",
        font=F_S, fill=BLACK)

page.save("mask-family-sheet.png")
print("saved mask-family-sheet.png  %dx%d" % page.size)
print("450 group: %d files, %d distinct pictures, %d distinct alphas"
      % (len(group450), n_pics, len({d["ah"] for d in group450})))
for d in group450:
    print("   %-46s R %.2f px  %.2f%%" % (d["path"], d["R"], 100.0 * d["R"] / d["W"]))
