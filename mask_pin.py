"""Pin the mask of the supplied Gemini image against the 450 px app-icon mask,
and check the second 354 copy that lives in the Default collection."""

import io
import os

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
SRC = "icon-check"
SUP = "image-2"


def png(path):
    b = open(path, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def load(path):
    im = Image.open(io.BytesIO(png(path)))
    im.load()
    return np.asarray(im.convert("RGBA")).astype(int)


sup = load(SUP)
sa = sup[:, :, 3]
fam = load(os.path.join(SRC, "image-2"))[:, :, 3]
print("supplied %s   family 450 mask %s" % (sa.shape, fam.shape))


def span250(v):
    i = np.nonzero(v > 250)[0]
    return (int(i[0]), int(i[-1])) if len(i) else None


def span0(v):
    i = np.nonzero(v > 0)[0]
    return (int(i[0]), int(i[-1])) if len(i) else None


for lbl, v in (("supplied row0", sa[0]), ("supplied col0", sa[:, 0]),
               ("family   row0", fam[0]), ("family   col0", fam[:, 0])):
    print("  %-14s a>250 %-12s  a>0 %-12s" % (lbl, span250(v), span0(v)))

print("\nbest integer offset of the 450 mask under the supplied 354 window")
best = None
for dy in range(-8, 9):
    for dx in range(-8, 9):
        y0, x0 = dy, dx
        if y0 < 0 or x0 < 0 or y0 + 354 > 450 or x0 + 354 > 450:
            continue
        w = fam[y0 : y0 + 354, x0 : x0 + 354]
        d = np.abs(w - sa)
        score = float(d.mean())
        if best is None or score < best[0]:
            best = (score, dx, dy, int(d.max()), int((d > 8).sum()))
score, dx, dy, mx, n8 = best
print("  best dx=%d dy=%d  mean|da| %.3f  max %d  px>8 %d" % (dx, dy, score, mx, n8))

w = fam[dy : dy + 354, dx : dx + 354]
for th in (0, 127, 250):
    a1, a2 = sa > th, w > th
    iou = (a1 & a2).sum() / max(1, (a1 | a2).sum())
    print("  thresholded at %3d: mask IoU %.5f  differing px %d" % (th, iou, int((a1 ^ a2).sum())))

print("\nfamily mask at that window: corners",
      [int(w[0, 0]), int(w[0, -1]), int(w[-1, 0]), int(w[-1, -1])],
      " supplied corners",
      [int(sa[0, 0]), int(sa[0, -1]), int(sa[-1, 0]), int(sa[-1, -1])])

# side by side of masks
out = Image.new("L", (354 * 2 + 16, 354), 255)
out.paste(Image.fromarray(sa.astype(np.uint8)), (0, 0))
out.paste(Image.fromarray(w.astype(np.uint8)), (370, 0))
out.save("mask-supplied-vs-store-family.png")
print("\nwrote mask-supplied-vs-store-family.png (alpha only: supplied | Apple-store 450 mask)")

# second 354 copy
other = os.path.join(SRC, "shared/image")
if os.path.exists(other):
    o = load(other)
    d = np.abs(o[:, :, :3] - sup[:, :, :3]).max(axis=2)
    da = np.abs(o[:, :, 3] - sa)
    print("\nshared/image (354) vs supplied image-2:")
    print("  identical pixels: %s   max RGB %d   max alpha %d   px RGB>4: %d"
          % (bool(d.max() == 0), d.max(), da.max(), int((d > 4).sum())))

# does the family mask, applied to a 1024 Gemini render at 450, reproduce it?
# (already established) -> check just the mask boundary alignment of the crop
rows = [(y, span250(sa[y]), span250(w[y])) for y in (0, 1, 2, 3, 5, 8, 16, 32, 64, 126)]
print("\nrow : supplied span / store-family span")
for y, s1, s2 in rows:
    print("  %3d : %-14s %-14s" % (y, s1, s2))
