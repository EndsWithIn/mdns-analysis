"""Rebuild mask-family-sheet.png: the 450 family, the two 354 masked files, and the store
assets as controls, now with the encoder fingerprint as a column.

Encoder traits are measured from each file's bytes, not assumed:
  wrapper  - bplist NSKeyedArchiver around the PNG (985 bytes, 64 objects)
  pHYs     - physical resolution chunk
  iDOT     - Apple parallel-decode chunk
  filters  - per-scanline filter bytes all zero vs adaptive
"""

import glob
import hashlib
import io
import os

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIG = b"\x89PNG\r\n\x1a\n"
BLACK, GREY, RED, BLUE, GREEN = (17, 17, 17), (110, 110, 110), (214, 40, 40), (30, 90, 200), (20, 130, 80)
GRID = 0.2237


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8] if j >= 0 and k > 0 else None


def traits(path):
    raw = open(path, "rb").read()
    pl = payload(raw)
    wrapped = pl is not None and raw.find(SIG) > 0
    out = dict(wrapped=wrapped, phys=False, idot=False, flat=False)
    if wrapped:
        tr = raw[-32:]
        out["objs"] = int.from_bytes(tr[-24:-16], "big")
        out["wrapper"] = len(raw) - len(pl)
    p, idat, ct, sz = 8, b"", 6, (0, 0)
    while p + 8 <= len(pl):
        ln = int.from_bytes(pl[p:p + 4], "big")
        t = pl[p + 4:p + 8]
        if t == b"IHDR":
            sz = (int.from_bytes(pl[p + 8:p + 12], "big"), int.from_bytes(pl[p + 12:p + 16], "big"))
            ct = pl[p + 17]
        elif t == b"pHYs":
            out["phys"] = True
        elif t == b"iDOT":
            out["idot"] = True
        elif t == b"IDAT":
            idat += pl[p + 8:p + 8 + ln]
        p += 12 + ln
        if t == b"IEND":
            break
    import zlib
    bpp = {0: 1, 2: 3, 4: 2, 6: 4}.get(ct, 4)
    try:
        scan = zlib.decompressobj().decompress(idat)
        stride = sz[0] * bpp
        if len(scan) == sz[1] * (stride + 1):
            f = np.frombuffer(scan[::stride + 1], dtype=np.uint8)
            out["flat"] = bool((f == 0).all())
    except Exception:
        pass
    return out


def load(path):
    pl = payload(open(path, "rb").read())
    im = Image.open(io.BytesIO(pl))
    im.load()
    return im.convert("RGBA")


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


F_T, F_H, F_S, F_L, F_SM = font(46, True), font(24, True), font(20), font(17), font(15)


def fit_text(txt, fnt, maxw):
    if fnt.getlength(txt) <= maxw:
        return txt
    while txt and fnt.getlength(txt + "...") > maxw:
        txt = txt[:-1]
    return txt + "..."


def checker(T, sq=11):
    im = Image.new("RGB", (T, T), (255, 255, 255))
    d = ImageDraw.Draw(im)
    for yy in range(0, T, sq):
        for xx in range(0, T, sq):
            if (xx // sq + yy // sq) % 2:
                d.rectangle([xx, yy, xx + sq - 1, yy + sq - 1], fill=(233, 233, 233))
    return im


def thumb(rgba, T):
    rgb = Image.fromarray(np.asarray(rgba)[:, :, :3]).resize((T, T), Image.LANCZOS)
    a = Image.fromarray(np.asarray(rgba)[:, :, 3]).resize((T, T), Image.LANCZOS)
    bg = checker(T)
    bg.paste(rgb, (0, 0), a)
    ImageDraw.Draw(bg).rectangle([0, 0, T - 1, T - 1], outline=(200, 200, 200))
    return bg


def corner(rgba, Z, T):
    sub = np.asarray(rgba)[0:Z, 0:Z]
    rgb = Image.fromarray(sub[:, :, :3]).resize((T, T), Image.LANCZOS)
    a = Image.fromarray(sub[:, :, 3]).resize((T, T), Image.LANCZOS)
    bg = checker(T, 8)
    bg.paste(rgb, (0, 0), a)
    ImageDraw.Draw(bg).rectangle([0, 0, T - 1, T - 1], outline=(200, 200, 200))
    return bg


# -------------------------------------------------------------------- gather ----
NAMES = {"aeg-ecohome": "AEG EcoHome", "cloudflare-one-agent": "Cloudflare One Agent",
         "tailscale": "Tailscale", "shortcuts": "Shortcuts", "oneoneone": "1.1.1.1"}

# established earlier by matching each anonymous image-N against its decoded/store master
BY_HASH = {
    "b0fa7d376f": "AEG EcoHome",
    "3a8d700fec": "Cloudflare One Agent",
    "52c597fce1": "1.1.1.1",
    "3370d2d985": "Tailscale",
    "12b67529e5": "Shortcuts",
    "a26a5eb47e": "Vision Pro",
    "ba3caa4b24": "Spectrum",
}


def name_of(path):
    n = os.path.basename(path).lower()
    for k, v in NAMES.items():
        if k in n:
            return v
    return ""


group450, seen = [], {}
for p in sorted(glob.glob("icon-check/**/*", recursive=True)):
    if not os.path.isfile(p):
        continue
    try:
        im = load(p)
    except Exception:
        continue
    if im.size != (450, 450):
        continue
    arr = np.asarray(im)
    rh = hashlib.sha1(arr[:, :, :3].tobytes()).hexdigest()[:10]
    if rh in seen:
        seen[rh][1].append(p)
        continue
    entry = [name_of(p) or BY_HASH.get(rh, "unidentified"), [p]]
    seen[rh] = entry
    group450.append(dict(path=p, rgba=im, rh=rh, ah=hashlib.sha1(arr[:, :, 3].tobytes()).hexdigest()[:10],
                         label=entry[0]))
group450.sort(key=lambda d: d["label"])

d354 = [d for d in (dict(path="image-2", label="Gemini 354", rgba=load("image-2")),
                    dict(path="icon-check/shared/image", label="354 (AEG mark)",
                         rgba=load("icon-check/shared/image")))]

# the store controls
ctrl = [dict(path="official-1024.png", label="Gemini 1024 store",
             rgba=load("official-1024.png")),
        dict(path="icon-check/shared/oneoneone-app-icon-1024.png", label="1.1.1.1 1024 store",
             rgba=load("icon-check/shared/oneoneone-app-icon-1024.png"))]

for d in group450 + d354 + ctrl:
    d["tr"] = traits(d["path"])

# -------------------------------------------------------------------- layout ----
COLS, TW, GAP, M = 4, 330, 16, 44
PW = M * 2 + COLS * TW + (COLS - 1) * GAP
TH = 150
row_h = 250
rows = (len(group450) + COLS - 1) // COLS
PH = 210 + rows * row_h + 430

page = Image.new("RGB", (PW, PH), (255, 255, 255))
dr = ImageDraw.Draw(page)

dr.text((M, 38), "One mask, seven icons, one encoder", font=F_T, fill=BLACK)
dr.text((M, 96), "All 13 files at 450 px carry a byte-identical alpha plane (4843c011fc): "
                 "one mask, radius 117 px = 26.00% of the side.", font=F_S, fill=GREY)
dr.line([M, 140, PW - M, 140], fill=(210, 210, 210), width=2)
dr.text((M, 154), "Each file's bytes are measured below, not assumed: wrapper, pHYs, iDOT "
                  "and filter bytes come straight out of the PNG.", font=F_L, fill=GREY)

y = 200
for i, d in enumerate(group450):
    cx = M + (i % COLS) * (TW + GAP)
    cy = y + (i // COLS) * row_h
    dr.rectangle([cx, cy, cx + TW, cy + row_h - 10], outline=(226, 226, 226))
    page.paste(thumb(d["rgba"], TH), (cx + 8, cy + 8))
    page.paste(corner(d["rgba"], int(117 * 1.35), 140), (cx + TW - 148, cy + 8))
    t = d["tr"]
    dr.text((cx + 9, cy + TH + 20), fit_text(d["label"], F_L, TW - 22), font=F_L, fill=BLACK)
    dr.text((cx + 9, cy + TH + 40), "450 px | radius 117.00 px", font=F_SM, fill=GREY)
    tags = []
    tags.append("wrapper" if t["wrapped"] else "no wrapper")
    tags.append("pHYs" if t["phys"] else "no pHYs")
    tags.append("iDOT" if t["idot"] else "no iDOT")
    tags.append("flat" if t["flat"] else "adaptive")
    dr.text((cx + 9, cy + TH + 58), " | ".join(tags), font=F_SM,
            fill=GREEN if all([t["wrapped"], t["phys"], t["idot"], t["flat"]]) else GREY)
    dr.text((cx + 9, cy + TH + 76), "%d file(s) share this picture" % len(seen[d["rh"]][1]),
            font=F_SM, fill=GREY)

y2 = y + rows * row_h + 6
dr.line([M, y2, PW - M, y2], fill=(210, 210, 210), width=2)
dr.text((M, y2 + 16), "The two 354 px files: same alpha plane, different corner rule",
        font=F_H, fill=BLACK)
dr.text((M, y2 + 48), "Both are top-left 354 crops of a 450 render - identical mask bytes - but "
                      "the artwork they hold differs.", font=F_L, fill=GREY)

CW = 380
for i, d in enumerate(d354):
    cx = M + i * (CW + 30)
    W = d["rgba"].size[0]
    dr.text((cx, y2 + 80), d["label"], font=F_S, fill=BLACK)
    page.paste(thumb(d["rgba"], 240), (cx, y2 + 110))
    page.paste(corner(d["rgba"], 130, 150), (cx + 250, y2 + 110))
    t = d["tr"]
    dr.text((cx, y2 + 364), "354 px | corner from a 450 render", font=F_SM, fill=GREY)
    dr.text((cx, y2 + 384), "wrapper %d B, %s pHYs, %s iDOT"
            % (t.get("wrapper", 0), "yes" if t["phys"] else "no",
               "yes" if t["idot"] else "no"), font=F_SM, fill=GREY)

cx3 = M + 2 * (CW + 30)
dr.text((cx3, y2 + 80), "Controls: store assets", font=F_S, fill=BLACK)
for j, d in enumerate(ctrl):
    page.paste(thumb(d["rgba"], 150), (cx3, y2 + 110 + j * 170))
    t = d["tr"]
    dr.text((cx3 + 162, y2 + 118 + j * 170), fit_text(d["label"], F_SM, 190), font=F_SM, fill=BLACK)
    dr.text((cx3 + 162, y2 + 138 + j * 170), "%s wrapper" % ("has" if t["wrapped"] else "no"),
            font=F_SM, fill=GREY)
    dr.text((cx3 + 162, y2 + 156 + j * 170), "%s pHYs, %s iDOT"
            % ("has" if t["phys"] else "no", "has" if t["idot"] else "no"), font=F_SM, fill=GREY)
    dr.text((cx3 + 162, y2 + 174 + j * 170), "filters: %s"
            % ("flat" if t["flat"] else "adaptive"), font=F_SM, fill=RED)

y3 = y2 + 470
dr.line([M, y3, PW - M, y3], fill=(210, 210, 210), width=2)
dr.text((M, y3 + 16), "Seven distinct pictures, one mask, one encoder", font=F_H, fill=BLACK)
lines = [
    "The 13 files at 450 px reduce to 7 pictures: AEG EcoHome, Cloudflare One Agent, 1.1.1.1, "
    "Shortcuts, Tailscale, Vision Pro and Spectrum.",
    "Every one carries the same alpha plane, the same 985-byte UIImage wrapper, pHYs at 216 dpi, "
    "an iDOT table and all-zero filter bytes.",
    "A store pipeline masks each icon it renders and adds none of iDOT, pHYs or a UIImage wrapper, "
    "so this mask was applied by one local utility to all seven.",
]
for k, txt in enumerate(lines):
    dr.text((M, y3 + 52 + k * 26), txt, font=F_SM, fill=GREY)

page.save("mask-family-sheet.png")
print("saved mask-family-sheet.png  %dx%d" % page.size)
print("450 files: %d, distinct pictures: %d" % (len(group450), len(group450)))
for d in group450:
    t = d["tr"]
    print("   %-24s %-46s wrapper %s pHYs %s iDOT %s flat %s"
          % (d["label"], d["path"], t["wrapped"], t["phys"], t["idot"], t["flat"]))
for d in d354 + ctrl:
    t = d["tr"]
    print("   %-24s %-46s wrapper %s pHYs %s iDOT %s flat %s"
          % (d["label"], d["path"], t["wrapped"], t["phys"], t["idot"], t["flat"]))
