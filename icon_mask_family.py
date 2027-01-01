"""Is the 354 px Gemini image masked with the same 450 px mask asset as the
other shared icons, and is it a pixel-exact top-left crop of it?"""

import io
import os

import numpy as np
from PIL import Image

SRC = "icon-check"
SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    if j < 0:
        return None
    k = b.find(b"IEND", j)
    return b[j : k + 8] if k > 0 else None


def rgba(path):
    b = payload(open(path, "rb").read())
    if not b:
        return None
    try:
        im = Image.open(io.BytesIO(b))
        im.load()
    except Exception:
        return None
    return np.asarray(im.convert("RGBA")).astype(int)


imgs = {}
for root, _d, files in os.walk(SRC):
    for f in files:
        p = os.path.join(root, f)
        a = rgba(p)
        if a is not None and a.shape[:2] != (1125, 1611):
            imgs[os.path.relpath(p, SRC)] = a

sizes = {}
for k, v in imgs.items():
    sizes.setdefault(v.shape[:2], []).append(k)
for s, ks in sizes.items():
    print(s, len(ks), "images")

full = {k: v for k, v in imgs.items() if v.shape[:2] == (450, 450)}
crop = {k: v for k, v in imgs.items() if v.shape[:2] == (354, 354)}
print("\n450 px candidates:", len(full), " 354 px:", list(crop))

# reference mask: alpha of one full 450 icon
ref_name = sorted(full)[0]
ref_a = full[ref_name][:, :, 3]
print("\nreference mask:", ref_name)

print("\ncorner curve of the 450 mask: first fully-opaque x per row")
for y in range(0, 12):
    row = np.nonzero(ref_a[y] > 250)[0]
    print("  row %2d  first=%s  last=%s" % (y, row[0] if len(row) else "-", row[-1] if len(row) else "-"))

print("\nsame mask across every 450 px icon?")
for k in sorted(full):
    a = full[k][:, :, 3]
    d = np.abs(a - ref_a)
    print("  %-46s identical=%-5s max|da|=%d  pixels!=0: %d" % (k, bool(d.max() == 0), d.max(), int((d > 0).sum())))

print("\ndoes the 354 crop's alpha equal the top-left 354 of that mask?")
for k, v in crop.items():
    a = v[:, :, 3]
    d = np.abs(a - ref_a[:354, :354])
    print("  %-46s identical=%-5s max|da|=%d  pixels!=0: %d rows-profile-equal=%s"
          % (k, bool(d.max() == 0), d.max(), int((d > 0).sum()),
             bool(np.array_equal(a[0], ref_a[0][:354]))))

print("\ninterior alpha (5..349) of the crop:", sorted(set(np.unique(crop[list(crop)[0]][5:349, 5:349, 3]).tolist()))[:6])
