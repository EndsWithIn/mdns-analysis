"""Group the 450 px icon family, and test each member's top-left 354 crop
against the supplied Gemini image (project root 'image-2')."""

import hashlib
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
    return np.asarray(im.convert("RGBA")).astype(int), hashlib.sha256(b).hexdigest()[:16]


supplied, sup_hash = load("image-2")
print("supplied (project root image-2): %s  payload sha %s" % (supplied.shape[:2], sup_hash))

items = {}
for root, _d, files in os.walk(SRC):
    for f in sorted(files):
        p = os.path.join(root, f)
        got = load(p)
        if got:
            items[os.path.relpath(p, SRC)] = got

print("\nidentical file payloads:")
byhash = {}
for k, (A, h) in items.items():
    byhash.setdefault(h, []).append(k)
for h, ks in byhash.items():
    if len(ks) > 1:
        print("  %s -> %s" % (h, ks))
print("  supplied hash repeated:", [k for k, (A, h) in items.items() if h == sup_hash])

print("\neach image: size, payload hash, mean RGB of opaque pixels, corner-alpha signature")
for k in sorted(items):
    A, h = items[k]
    a = A[:, :, 3]
    op = a > 250
    mean = A[:, :, :3][op].mean(axis=0) if op.any() else np.array([0, 0, 0])
    c = (int(a[0, 0]), int(a[0, -1]), int(a[-1, 0]), int(a[-1, -1]))
    print("  %-46s %-9s %s  rgb %3.0f,%3.0f,%3.0f  corners %s"
          % (k, "%dx%d" % A.shape[:2], h, mean[0], mean[1], mean[2], c))

print("\ntop-left 354 crop of every 450 px member, diffed against the supplied image")
fam = {k: v[0] for k, v in items.items() if v[0].shape[:2] == (450, 450)}
sup = supplied[:, :, :3]
rowsout = []
for k in sorted(fam):
    A = fam[k]
    crop = A[:354, :354, :3]
    d = np.abs(crop - sup).max(axis=2)
    rowsout.append((float(np.median(d)), float(d.mean()), int((d > 8).sum()), k, crop, A))
rowsout.sort()
for med, mean, big, k, crop, A in rowsout:
    print("  %-46s median %3.0f  mean %5.1f  px>8 %6d" % (k, med, mean, big))

med, mean, big, kbest, crop, A = rowsout[0]
out = Image.new("RGBA", (354 * 3 + 20, 354), (255, 255, 255, 255))
out.alpha_composite(Image.fromarray(supplied.astype(np.uint8)), (0, 0))
out.alpha_composite(Image.fromarray(crop.astype(np.uint8)), (364, 0))
diff = np.abs(crop - sup).max(axis=2)
vis = np.zeros((354, 354, 4), np.uint8)
vis[:, :, 0] = np.clip(diff * 8, 0, 255)
vis[:, :, 1] = 255 - vis[:, :, 0]
vis[:, :, 3] = 255
out.alpha_composite(Image.fromarray(vis), (728, 0))
out.save("icon-family-best-match.png")
print("\nwrote icon-family-best-match.png  (supplied | TL crop of %s | amplified diff)" % kbest)

# also check the standalone 354 image
if "shared/image" in items:
    O = items["shared/image"][0]
    d = np.abs(O[:, :, :3] - sup).max(axis=2)
    print("\nshared/image (354) vs supplied: median %d mean %.1f px>8 %d  identical=%s"
          % (np.median(d), d.mean(), int((d > 8).sum()), bool(d.max() == 0)))
