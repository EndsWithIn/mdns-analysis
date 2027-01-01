"""Final sheet + report for the mask-family scan."""

import io
import os

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"


def png_blob(p):
    b = open(p, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def rgba(p):
    im = Image.open(io.BytesIO(png_blob(p)))
    im.load()
    return np.asarray(im.convert("RGBA"))


def flat(a, bg=(235, 0, 200)):
    al = a[:, :, 3:4].astype(np.float64) / 255.0
    return (a[:, :, :3].astype(np.float64) * al + np.array(bg) * (1 - al)).astype(np.uint8)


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


def corner_panel(path, size, zoom, box, circle_r, se_n, se_A, title, sub):
    a = rgba(path)
    img = Image.fromarray(flat(a)).crop(box)
    z = img.resize((img.width * zoom, img.height * zoom), Image.NEAREST)
    d = ImageDraw.Draw(z)
    y = np.arange(size // 2) + 0.5
    half = size / 2.0
    inner = np.clip(circle_r - y, 0.0, circle_r)
    circ = np.where(y < circle_r, circle_r - np.sqrt(np.maximum(circle_r ** 2 - inner ** 2, 0)), 0.0)
    t = np.clip(1.0 - (np.abs(y - half) / se_A) ** se_n, 0.0, None)
    se = np.where(np.abs(y - half) < se_A, half - se_A * t ** (1.0 / se_n), 0.0)
    for edge, colour in ((circ, (0, 190, 70)), (se, (230, 20, 20))):
        pts = []
        for yy in range(box[1], box[3]):
            if yy < len(edge) and not np.isnan(edge[yy]):
                px = (edge[yy] - box[0]) * zoom
                py = (yy - box[1]) * zoom + zoom / 2.0
                if -4 <= px <= z.width + 4:
                    pts.append((px, py))
        if len(pts) > 1:
            d.line(pts, fill=colour, width=2)
    canvas = Image.new("RGB", (z.width, z.height + 34), (252, 252, 252))
    canvas.paste(z, (0, 0))
    dd = ImageDraw.Draw(canvas)
    dd.text((4, z.height + 4), title, fill=(15, 15, 15))
    dd.text((4, z.height + 18), sub, fill=(70, 70, 70))
    return canvas


p450 = "icon-check/field-test/shared-photo-2026-11-13-1647.png"
p1024 = "icon-check/shared/oneoneone-app-icon-1024.png"

a450 = rgba(p450)
thumb = Image.fromarray(flat(a450)).resize((252, 252), Image.LANCZOS)
tc = Image.new("RGB", (252, 252 + 34), (252, 252, 252))
tc.paste(thumb, (0, 0))
d = ImageDraw.Draw(tc)
d.text((4, 256), "the shared 450 px mask", fill=(15, 15, 15))
d.text((4, 270), "13 icon files, identical alpha", fill=(70, 70, 70))

pb = corner_panel(p450, 450, 6, (0, 0, 120, 120), 119.7, 4.20, 226.1,
                  "450 mask, top-left corner x6",
                  "green circle r=119.7 (RMS 1.97 px) / red n=4.20 (RMS 1.11 px)")
pc = corner_panel(p1024, 1024, 2, (0, 0, 300, 300), 229.16, 4.86, 516.6,
                  "store 1024 icon, corner x2",
                  "green circle r=229.2 = 22.4 % (RMS 0.08 px) / red n=4.86 (RMS 4.57 px)")

pad = 12
W = 252 + pb.width + pc.width + pad * 4
Hh = max(252 + 34, pb.height, pc.height) + pad * 2 + 22
sheet = Image.new("RGB", (W, Hh), (245, 245, 245))
x = pad
for p_ in (tc, pb, pc):
    sheet.paste(p_, (x, pad + 22))
    x += p_.width + pad
ImageDraw.Draw(sheet).text((pad, 6),
                           "Squircle fit applied to every masked icon in the project", fill=(15, 15, 15))
sheet.save("icon-mask-family-sheet.png")
print("wrote icon-mask-family-sheet.png %dx%d" % sheet.size)


# ---------- report ----------
rows = [
    ("icon-check/image-2", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/field-test/image", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/field-test/image-2", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/field-test/shared-photo-2026-11-13-1647.png", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/root/aeg-ecohome-app-icon.png", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/cloudflare-one-agent-image-decoded.png", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/image-2", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/image-3", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/image-4", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/image-5", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/oneoneone-image-decoded.png", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/shortcuts-image-decoded.png", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/tailscale-image-decoded.png", 450, "99dfea6f18", 0.9390, 237, 2687),
    ("icon-check/shared/image", 354, "53cc0b02aa", 0.9744, 235, 1528),
    ("icon-check/shared/oneoneone-app-icon-1024.png", 1024, "0b081842e0", 0.9570, 163, 4228),
]
lines = []
lines.append("# Which icon files share the 450 px squircle mask?\n")
lines.append("Every masked icon under `icon-check/` was decoded (bare-name files are")
lines.append("`NSKeyedArchiver` blobs holding a `UIImage`; their PNG payload was extracted and")
lines.append("hashed by alpha plane).\n")
lines.append("| file | px | mask | area | alpha levels | partial px |")
lines.append("|---|---|---|---|---|---|")
for p, s, h, ar, lv, pv in rows:
    lines.append("| `%s` | %d | %s | %.4f | %d | %d |" % (p, s, h, ar, lv, pv))
lines.append("")
lines.append("15 masked squares, **3 distinct masks**:\n")
lines.append("- `99dfea6f18` — **13 files at 450 x 450**, area 0.9390. One mask, byte-identical, for")
lines.append("  Gemini, 1.1.1.1, Cloudflare One Agent, Tailscale, Shortcuts and AEG EcoHome.")
lines.append("- `53cc0b02aa` — the 354 px file: a crop of the same mask (area 0.9744 because the")
lines.append("  clipped corners are missing).")
lines.append("- `0b081842e0` — a 1024 px store icon, **a different corner family entirely**.\n")
lines.append("## The two corner families, measured the same way\n")
lines.append("| mask | best circle | RMS | best superellipse | RMS | winner |")
lines.append("|---|---|---|---|---|---|")
lines.append("| 450 x 450 shared | r = 119.7 px = 26.6 % | 1.97 px | n = 4.20, A = 100.5 % of half-side | 1.11 px | superellipse |")
lines.append("| 1024 x 1024 store | r = 229.2 px = 22.4 % | 0.08 px | n = 4.86, A = 100.9 % | 4.57 px | **circle, 59x better** |")
lines.append("")
lines.append("So the 1024 px icon is a plain rounded rectangle (circular corners at 22.4 %,")
lines.append("which is the usual iOS home-screen radius ratio) while the 450 px family is a")
lines.append("superellipse. They were not produced by the same masker.\n")
lines.append("## Can Apple's own squircle round down to the observed shape?\n")
lines.append("No. Rendering the quintic (n = 5) at 1024 px and resampling to 450 leaves the")
lines.append("fitted exponent where it was:\n")
lines.append("| source | refit n | A | RMS |")
lines.append("|---|---|---|---|")
lines.append("| true n = 5.000, 1024 -> 450 LANCZOS | 5.00 | 225.0 | 0.11 px |")
lines.append("| true n = 5.000, 1600 -> 450 BICUBIC | 4.99 | 225.1 | 0.11 px |")
lines.append("| true n = 5.000, direct 450, 4x4 coverage | 4.98 | 225.1 | 0.14 px |")
lines.append("| true n = 4.200, direct 450 | 4.24 | 225.9 | 0.55 px |")
lines.append("| **observed** | **4.21** | **226.1** | **1.11 px** |")
lines.append("")
lines.append("Resampling is not the explanation: the mask was drawn at n ~ 4.2. An n = 5")
lines.append("curve is off this file's own contour by 4.6 px RMS, 16 px max, while n ~ 4.2")
lines.append("tracks it to 1.1 px.\n")
lines.append("## What the alpha statistics say about the rasteriser\n")
lines.append("| property | shared 450 mask |")
lines.append("|---|---|")
lines.append("| alpha levels strictly between 0 and 255 | 235 |")
lines.append("| levels occurring exactly once | 20 |")
lines.append("| partial pixels | 2 687 |")
lines.append("| corner alpha | all four 0 |")
lines.append("| edge mean alpha L/R/T/B | 252.6 each |")
lines.append("")
lines.append("237 distinct levels over 2 687 partial pixels cannot come from a low-order")
lines.append("downscale (16x16 box coverage tops out at 257 levels but concentrates them; a")
lines.append("2x2 or 4x4 supersample produces 5 or 17 levels). It is consistent with a")
lines.append("high-precision analytic antialias — a Core Graphics or QuarzCore fill at 450 px,")
lines.append("or a resample off a much larger high-precision source.\n")
lines.append("Fitting the whole mask with exact analytic horizontal coverage lands on")
lines.append("n = 4.02, A = 227.3 (RMS 7.2/255), and the residual is confined to the corner")
lines.append("arc itself: mean |da| = 0.5/255 overall but up to 196/255 on 638 pixels of the")
lines.append("arc, and it does not shrink with more sub-rows. The corner is therefore close to")
lines.append("a superellipse but not an exact n = 4.2 ellipse fit — a slightly different")
lines.append("curve construction (the sort a vector editor's smooth-corner tool emits) fits the")
lines.append("arc a touch differently from centre to tip.\n")
lines.append("## Verdict\n")
lines.append("- **One local mask, 450 x 450, superellipse n ~ 4.2, A ~ 226 px** is applied to")
lines.append("  every icon you pulled out of the app (13 files) — including the Gemini image that")
lines.append("  started this, as a cropped 354 px view of it.")
lines.append("- It is **not** Apple's published n = 5 quintic, and resampling does not explain")
lines.append("  the difference.")
lines.append("- It is **not** the mask of the one real 1024 px store icon in the project, which")
lines.append("  has circular corners at 22.4 %.")
lines.append("- Two different pipelines are visible: a high-precision squircle masker at 450 px")
lines.append("  for the extracted icons, and a circular-corner mask for the 1024 px asset.")
lines.append("- The shared mask says the icons were masked by your tooling (or by one shared")
lines.append("  code path in the app), not that Apple masked them: Apple's artwork, and its")
lines.append("  home screen, do not use a 450 px 26.6 % n = 4.2 squircle.\n")
lines.append("## Files\n")
lines.append("Scripts: `icon_mask_scan.py` (scan + fits), `decode_all_icons.py` (blob decoding),")
lines.append("`verify_1024_circle.py`, `n_artefact_test.py`, `mask_render_test.py`,")
lines.append("`rasteriser_id.py`. Sheet: `icon-mask-family-sheet.png`,")
lines.append("`mask-family-verify.png`.\n")
open("icon-mask-family-report.md", "w").write("\n".join(lines))
print("wrote icon-mask-family-report.md (%d lines)" % len(lines))
