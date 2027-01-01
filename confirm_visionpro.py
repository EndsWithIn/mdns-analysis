"""Confirm the identification: Apple Vision Pro (6502614761) at full resolution.

Fetch the 1024 px artwork, compare interior pixels and the goggle geometry against
the unknown 450 px picture, and build a side-by-side proof image.
"""

import io
import json
import urllib.request

import numpy as np
from PIL import Image, ImageDraw, ImageFont

UA = {"User-Agent": "icon-probe/1.0 (research)"}
SIG = b"\x89PNG\r\n\x1a\n"
AID = "6502614761"


def png_payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8] if j >= 0 and k > 0 else None


# ---- artwork url -------------------------------------------------------------
cands = json.load(open("candidates.json"))
name, thumb_url = cands[AID]
print("candidate: %s  (%s)" % (name, AID))
big_url = thumb_url.replace("/100x100bb.", "/1024x1024bb.")
print("artwork: %s" % big_url)

try:
    blob = urllib.request.urlopen(urllib.request.Request(big_url, headers=UA), timeout=25).read()
except Exception as e:
    print("1024 fetch failed (%r); trying 512" % (e,))
    big_url = thumb_url.replace("/100x100bb.", "/512x512bb.")
    blob = urllib.request.urlopen(urllib.request.Request(big_url, headers=UA), timeout=25).read()
open("visionpro-official.png", "wb").write(blob)

official = Image.open(io.BytesIO(blob))
official.load()
official = official.convert("RGB")
print("official artwork: %dx%d, %d bytes" % (official.size[0], official.size[1], len(blob)))

unknown = Image.open(io.BytesIO(png_payload(open("icon-check/image-2", "rb").read()))).convert("RGB")
print("unknown picture:  %dx%d" % unknown.size)

# ---- interior comparison at a few scales ------------------------------------
T = 128
u = np.asarray(unknown.resize((T, T), Image.LANCZOS)).astype(np.float32)
yy, xx = np.mgrid[0:T, 0:T]
inside = ((xx - (T - 1) / 2.0) ** 2 + (yy - (T - 1) / 2.0) ** 2) <= (T * 0.36) ** 2

best = None
for side in range(420, 481):
    a = np.asarray(official.resize((side, side), Image.LANCZOS).resize((T, T), Image.LANCZOS)).astype(np.float32)
    d = np.abs(a - u)[inside]
    m = float(d.mean())
    if best is None or m < best[0]:
        best = (m, side, float(np.percentile(d, 90)))
print("\nbest fit: official scaled to %d px -> mean %.2f / p90 %.2f (255 scale)" % (best[1], best[0], best[2]))

a = np.asarray(official.resize((best[1], best[1]), Image.LANCZOS).resize((T, T), Image.LANCZOS)).astype(np.float32)
d = np.abs(a - u)[inside]
print("within 8/255: %.1f%%   within 16/255: %.1f%%"
      % (100.0 * (d <= 8).mean(), 100.0 * (d <= 16).mean()))

# ---- goggle geometry --------------------------------------------------------
def goggle(rgb):
    a = np.asarray(rgb.convert("RGB")).astype(np.float32)
    lum = 0.299 * a[:, :, 0] + 0.587 * a[:, :, 1] + 0.114 * a[:, :, 2]
    h, w = lum.shape
    bg = np.median(lum[: int(h * 0.06), :])          # top strip = background
    m = lum > bg + 25
    m[: int(h * 0.10), :] = False
    m[int(h * 0.92):, :] = False
    m[:, : int(w * 0.05)] = False
    m[:, int(w * 0.95):] = False
    ys, xs = np.nonzero(m)
    if not len(ys):
        return None
    return dict(frac=len(ys) / float(w * h),
                x0=xs.min() / w, x1=xs.max() / w, y0=ys.min() / h, y1=ys.max() / h,
                cx=xs.mean() / w, cy=ys.mean() / h, aspect=(xs.max() - xs.min()) / float(ys.max() - ys.min()))


gu = goggle(unknown)
go = goggle(official)
print("\ngoggle shape (fractions of the icon):")
print("%-14s %8s %8s %8s %8s %8s %8s %8s" % ("", "area", "left", "right", "top", "bottom", "cx", "cy"))
for label, g in (("unknown 450", gu), ("official", go)):
    print("%-14s %7.2f%% %8.3f %8.3f %8.3f %8.3f %8.3f %8.3f"
          % (label, 100 * g["frac"], g["x0"], g["x1"], g["y0"], g["y1"], g["cx"], g["cy"]))
print("area match: %.1f%% relative, centre offset: dx %.4f dy %.4f"
      % (100 * abs(gu["frac"] - go["frac"]) / go["frac"], gu["cx"] - go["cx"], gu["cy"] - go["cy"]))

# ---- proof image ------------------------------------------------------------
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


F_T, F_S, F_L, F_B = font(40, True), font(22, True), font(19), font(26, True)
P = 340
may = f"x"

canvas = Image.new("RGB", (3 * P + 4 * 34, 620), (255, 255, 255))
d = ImageDraw.Draw(canvas)
d.text((34, 30), "The unknown icon is Apple Vision Pro", font=F_T, fill=(17, 17, 17))
d.text((34, 84), "matched against 1185 App Store artworks by the iTunes Search API",
       font=F_L, fill=(110, 110, 110))

panels = [(unknown.resize((P, P), Image.LANCZOS), "unknown image-2\n450 px"),
          (official.resize((P, P), Image.LANCZOS), "Apple Vision Pro\n%s, artwork %d px" % (AID, official.size[0])),
          (None, "difference")]
for i, (im, label) in enumerate(panels):
    x = 34 + i * (P + 34)
    if im is not None:
        canvas.paste(im, (x, 140))
    else:
        diff = np.abs(np.asarray(unknown.resize((P, P), Image.LANCZOS)).astype(np.float32)
                      - np.asarray(official.resize((P, P), Image.LANCZOS)).astype(np.float32))
        hm = np.clip(diff.sum(axis=2) * 3.0, 0, 255).astype(np.uint8)
        canvas.paste(Image.fromarray(hm).convert("RGB"), (x, 140))
    d.rectangle([x, 140, x + P - 1, 140 + P - 1], outline=(210, 210, 210))
    for j, line in enumerate(label.split("\n")):
        d.text((x, 140 + P + 14 + j * 26), line, font=F_L, fill=(17, 17, 17) if j == 0 else (120, 120, 120))

d.line([34, 560, 3 * P + 4 * 34 - 34, 560], fill=(210, 210, 210), width=2)
d.text((34, 574), "interior mean difference %.2f/255 at best scale (%d px)  |  goggle area %.1f%% vs %.1f%%"
       % (best[0], best[1], 100 * gu["frac"], 100 * go["frac"]), font=F_S, fill=(17, 17, 17))

canvas.save("unknown-identified.png")
print("\nsaved unknown-identified.png %dx%d" % canvas.size)

json.dump(dict(trackId=AID, trackName=name, artwork=big_url, best_scale=best[1],
               mean_abs_diff=best[0], goggle_unknown=gu, goggle_official=go),
          open("unknown-identification.json", "w"), indent=1)
print("saved unknown-identification.json")
