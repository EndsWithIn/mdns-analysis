"""Identify the one unnamed picture (a26a5eb47e): render it big, dump its colours and
any embedded strings that might name it.
"""

import io
import os
import re

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
SRC = "icon-check/image-2"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8] if j >= 0 and k > 0 else None


raw = open(SRC, "rb").read()
pl = payload(raw)
print("file %s: %d bytes on disk, %d bytes PNG payload" % (SRC, len(raw), len(pl) if pl else 0))
print("container: %s" % ("bare PNG" if raw[:8] == SIG else "something wrapping a PNG (bplist?): "
                         + repr(raw[:8])))

im = Image.open(io.BytesIO(pl))
im.load()
im = im.convert("RGBA")
print("size %dx%d  mode %s" % (im.size[0], im.size[1], im.mode))

rgba = np.asarray(im)
print("alpha: min %d max %d  opaque px %d  clear px %d"
      % (rgba[:, :, 3].min(), rgba[:, :, 3].max(),
         int((rgba[:, :, 3] == 255).sum()), int((rgba[:, :, 3] == 0).sum())))

# dominant colours inside the opaque region
op = rgba[:, :, 3] > 200
px = rgba[op][:, :3].astype(np.int32)
q = (px // 8) * 8
keys, counts = np.unique(q, axis=0, return_counts=True)
order = np.argsort(-counts)
print("\ndominant colours (alpha>200), 8-level buckets:")
tot = counts.sum()
for i in order[:14]:
    r, g, b = keys[i]
    print("   #%02X%02X%02X  %6.2f%%  (%d px)" % (r, g, b, 100.0 * counts[i] / tot, counts[i]))

# where is the bright shape?
lum = (0.299 * rgba[:, :, 0] + 0.587 * rgba[:, :, 1] + 0.114 * rgba[:, :, 2])
lum[~op] = np.nan
print("\nluminance inside the icon: min %.0f  max %.0f  mean %.0f"
      % (np.nanmin(lum), np.nanmax(lum), np.nanmean(lum)))
bright = (lum > np.nanmean(lum) + 12) & op
ys, xs = np.nonzero(bright)
if len(ys):
    print("bright shape bbox: x %d..%d  y %d..%d  (%d%% of the icon area)"
          % (xs.min(), xs.max(), ys.min(), ys.max(),
             100.0 * len(ys) / (im.size[0] * im.size[1])))
    print("bright shape centre: x %.1f  y %.1f" % (xs.mean(), ys.mean()))

# any strings in the wrapping bytes, outside the PNG
if raw[:8] != SIG:
    outside = raw[:raw.find(SIG)] + raw[raw.find(b"IEND") + 8:]
    strs = re.findall(rb"[ -~]{4,}", outside)
    print("\nstrings in the wrapper (%d):" % len(strs))
    for s in strs[:60]:
        print("   %s" % s.decode("latin-1"))

# renders
W = im.size[0]
for bgname, bgcol in (("white", (255, 255, 255)), ("checker", None)):
    T = W * 2
    big = im.resize((T, T), Image.LANCZOS)
    if bgcol:
        canvas = Image.new("RGB", (T, T), bgcol)
    else:
        canvas = Image.new("RGB", (T, T), (255, 255, 255))
        d = __import__("PIL.ImageDraw", fromlist=["ImageDraw"]).Draw(canvas)
        for yy in range(0, T, 16):
            for xx in range(0, T, 16):
                if (xx // 16 + yy // 16) % 2:
                    d.rectangle([xx, yy, xx + 15, yy + 15], fill=(226, 226, 226))
    canvas.paste(big, (0, 0), big)
    canvas.save("unknown-%s.png" % bgname)
    print("saved unknown-%s.png (%dx%d)" % (bgname, T, T))

# silhouette on black, to read the shape
sil = Image.new("RGB", (W * 2, W * 2), (0, 0, 0))
mask = Image.fromarray(rgba[:, :, 3]).resize((W * 2, W * 2), Image.LANCZOS)
grey = Image.new("RGB", (W * 2, W * 2), (255, 255, 255))
sil.paste(grey, (0, 0), mask)
sil.save("unknown-silhouette.png")
print("saved unknown-silhouette.png")
