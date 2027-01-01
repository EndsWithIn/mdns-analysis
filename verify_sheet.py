"""Figure + numbers for the cross-check: shared 450 mask vs a real 1024 store icon."""

import io

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def rgba(p):
    raw = open(p, "rb").read()
    im = Image.open(io.BytesIO(payload(raw)) if raw[:8] == SIG else io.BytesIO(raw))
    im.load()
    return np.asarray(im.convert("RGBA"))


def contour_top(a, size):
    h = size // 2
    out = np.full(h, np.nan)
    for y in range(h):
        idx = np.nonzero(a[y, :] >= 127.5)[0]
        if not len(idx):
            continue
        j = int(idx[0])
        out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (127.5 - a[y, j - 1]) / (a[y, j] - a[y, j - 1])
    return out


def models(size):
    h = size // 2
    y = np.arange(h) + 0.5
    half = size / 2.0

    def circ(r):
        inner = np.clip(r - y, 0.0, r)
        return np.where(y < r, r - np.sqrt(np.maximum(r * r - inner * inner, 0.0)), 0.0)

    def se(A, n):
        t = np.clip(1.0 - (np.abs(y - half) / A) ** n, 0.0, None)
        return np.where(np.abs(y - half) < A, half - A * t ** (1.0 / n), 0.0)

    return circ, se, half, y


def fit_circ(xb, size):
    ok = ~np.isnan(xb)
    circ, se, half, _ = models(size)
    b = None
    for r in np.arange(0.18 * size, 0.30 * size, 0.01):
        s = float(np.sqrt(((circ(r)[ok] - xb[ok]) ** 2).mean()))
        if b is None or s < b[0]:
            b = (s, r)
    for r in np.arange(b[1] - 0.3, b[1] + 0.31, 0.005):
        s = float(np.sqrt(((circ(r)[ok] - xb[ok]) ** 2).mean()))
        if s < b[0]:
            b = (s, r)
    return b


def fit_se(xb, size):
    ok = ~np.isnan(xb)
    circ, se, half, _ = models(size)
    b = None
    for n in np.arange(3.0, 7.01, 0.05):
        for A in np.arange(0.95 * half, 1.10 * half, 0.0025 * half):
            s = float(np.sqrt(((se(A, n)[ok] - xb[ok]) ** 2).mean()))
            if b is None or s < b[0]:
                b = (s, A, n)
    for n in np.arange(b[2] - 0.1, b[2] + 0.101, 0.01):
        for A in np.arange(b[1] - 0.004 * half, b[1] + 0.0041 * half, 0.0005 * half):
            s = float(np.sqrt(((se(A, n)[ok] - xb[ok]) ** 2).mean()))
            if s < b[0]:
                b = (s, A, n)
    return b


def corner_panel(path, size, zoom, box, title):
    a = rgba(path)
    alpha = a[:, :, 3].astype(np.float64)
    xb = contour_top(alpha, size)
    sc, sr = fit_circ(xb, size)
    ss, sA, sn = fit_se(xb, size)
    circ, se, half, y = models(size)

    rgb = a[:, :, :3].astype(np.float64)
    al = (alpha / 255.0)[:, :, None]
    flat = (rgb * al + 255.0 * (1 - al)).astype(np.uint8)       # over white
    img = Image.fromarray(flat).convert("RGB").crop(box)
    z = img.resize((img.width * zoom, img.height * zoom), Image.NEAREST)
    d = ImageDraw.Draw(z)

    def draw_curve(edge, colour):
        pts = []
        for yy in range(box[1], box[3]):
            if yy < len(edge) and not np.isnan(edge[yy]):
                px = (edge[yy] - box[0]) * zoom
                py = (yy - box[1]) * zoom + zoom / 2.0
                if -2 <= px <= z.width + 2:
                    pts.append((px, py))
        if len(pts) > 1:
            d.line(pts, fill=colour, width=2)

    draw_curve(circ(sr), (0, 170, 60))
    draw_curve(se(sA, sn), (220, 40, 40))
    return z, (sr, sc, sn, sA, ss)


p450 = "icon-check/field-test/shared-photo-2026-11-13-1647.png"
p1024 = "icon-check/shared/oneoneone-app-icon-1024.png"
panel_a, ra = corner_panel(p450, 450, 8, (90, 0, 200, 110), "shared 450 mask")
panel_b, rb = corner_panel(p1024, 1024, 4, (180, 0, 420, 240), "store 1024 icon")

pad = 14
head = 30
W = panel_a.width + panel_b.width + pad * 3
Hh = max(panel_a.height, panel_b.height) + head + pad * 3 + 46
sheet = Image.new("RGB", (W, Hh), (250, 250, 250))
sheet.paste(panel_a, (pad, head + pad))
sheet.paste(panel_b, (pad * 2 + panel_a.width, head + pad))
d = ImageDraw.Draw(sheet)
d.text((pad, 10), "Corner contour: green = best circle, red = best superellipse", fill=(20, 20, 20))
y0 = head + pad * 2 + max(panel_a.height, panel_b.height)
d.text((pad, y0), "shared 450 mask: circle r=%.1f RMS %.2f | squircle n=%.2f RMS %.2f"
       % (ra[0], ra[1], ra[2], ra[4]), fill=(20, 20, 20))
d.text((pad, y0 + 18), "store 1024 icon: circle r=%.1f (%.2f%%) RMS %.2f | squircle n=%.2f RMS %.2f"
       % (rb[0], 100 * rb[0] / 1024, rb[1], rb[2], rb[4]), fill=(20, 20, 20))
sheet.save("mask-family-verify.png")
print("wrote mask-family-verify.png %dx%d" % sheet.size)
print("450 mask   : circle r=%.1f px (%.2f%%), RMS %.2f px | squircle n=%.2f A=%.1f (%.2f%%), RMS %.2f px"
      % (ra[0], 100 * ra[0] / 450, ra[1], ra[2], ra[3], 100 * ra[3] / 225.0, ra[4]))
print("1024 store : circle r=%.1f px (%.2f%%), RMS %.2f px | squircle n=%.2f A=%.1f (%.2f%%), RMS %.2f px"
      % (rb[0], 100 * rb[0] / 1024, rb[1], rb[2], rb[3], 100 * rb[3] / 512.0, rb[4]))
