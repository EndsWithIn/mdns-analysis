"""Compare the supplied Gemini image with the 450 px icons that carry the same
alpha mask, restricting the RGB diff to genuinely opaque pixels."""

import io
import os

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
SRC = "icon-check"


def payload(b):
    j = b.find(SIG)
    if j < 0:
        return None
    k = b.find(b"IEND", j)
    return b[j : k + 8] if k > 0 else None


def load(path):
    b = payload(open(path, "rb").read())
    if not b:
        return None
    im = Image.open(io.BytesIO(b))
    im.load()
    return np.asarray(im.convert("RGBA")).astype(int)


supplied = load("image-2")
sup_a = supplied[:, :, 3]
print("supplied 354 image: opaque px %d, partial %d, clear %d"
      % (int((sup_a > 250).sum()), int(((sup_a > 0) & (sup_a <= 250)).sum()), int((sup_a == 0).sum())))

items = {}
for root, _d, files in os.walk(SRC):
    for f in sorted(files):
        p = os.path.join(root, f)
        A = load(p)
        if A is not None and A.shape[:2] != (1611, 1125):
            items[os.path.relpath(p, SRC)] = A

print("\nalpha mask vs the top-left 354 of each 450 icon")
for k in sorted(items):
    A = items[k]
    if A.shape[:2] != (450, 450):
        continue
    a = A[:354, :354, 3]
    d = np.abs(a - sup_a)
    print("  %-46s max|da| %3d  differing px %5d  partial-in-family %4d  partial-supplied %4d"
          % (k, d.max(), int((d > 0).sum()), int(((a > 0) & (a < 255)).sum()),
             int(((sup_a > 0) & (sup_a < 255)).sum())))

print("\nRGB diff over pixels opaque in both (alpha>250):")
sup_rgb = supplied[:, :, :3]
res = []
for k in sorted(items):
    A = items[k]
    if A.shape[:2] != (450, 450):
        continue
    crop = A[:354, :354, :]
    m = (sup_a > 250) & (crop[:, :, 3] > 250)
    d = np.abs(crop[:, :, :3] - sup_rgb).max(axis=2)[m]
    res.append((float(np.median(d)), float(d.mean()), int((d <= 4).sum() * 100 / d.size), int(d.max()), int(m.sum()), k, crop))
res.sort()
for med, mean, pct4, mx, n, k, crop in res:
    print("  %-46s median %3.0f  mean %6.1f  within4 %5.1f%%  max %3d  (%d px)" % (k, med, mean, pct4, mx, n))

med, mean, pct4, mx, n, kbest, crop = res[0]
print("\nclosest: %s  (median %d, mean %.1f, within4 %.1f%%)" % (kbest, med, mean, pct4))

# side-by-side: supplied | best crop | amplified diff, all on white
W = 354
out = Image.new("RGB", (W * 3 + 24, W), (255, 255, 255))
out.paste(Image.fromarray(sup_rgb.astype(np.uint8)), (0, 0), Image.fromarray(sup_a.astype(np.uint8)))
out.paste(Image.fromarray(crop[:, :, :3].astype(np.uint8)), (W + 12, 0), Image.fromarray(crop[:, :, 3].astype(np.uint8)))
d = np.abs(crop[:, :, :3] - sup_rgb).max(axis=2)
vis = np.zeros((W, W, 3), np.uint8)
vis[:, :, 0] = np.clip(d * 8, 0, 255)
vis[:, :, 1] = 255 - vis[:, :, 0]
out.paste(Image.fromarray(vis), (2 * (W + 12), 0))
out.save("icon-family-best-match.png")
print("wrote icon-family-best-match.png")

# what does the supplied artwork actually look like, and the best family crop
Image.fromarray(sup_rgb.astype(np.uint8)).save("supplied-gemini-flat.png")
Image.fromarray(crop[:, :, :3].astype(np.uint8)).save("family-best-crop-flat.png")
