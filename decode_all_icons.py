"""Decode every archived plist under icon-check and classify the PNG alpha masks.

Restores the full icon family (the bare-name files are NSKeyedArchiver blobs holding a
UIImage) and reports which of them carry the shared 450 x 450 mask.
"""

import hashlib
import io
import os

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def pngs_in(path):
    """every embedded PNG payload in the file"""
    b = open(path, "rb").read()
    out = []
    start = b.find(SIG)
    while start != -1:
        k = b.find(b"IEND", start)
        if k == -1:
            break
        out.append(b[start : k + 8])
        start = b.find(SIG, k + 8)
    return out


paths = []
for root, _d, files in os.walk("icon-check"):
    for f in sorted(files):
        p = os.path.join(root, f)
        if f.lower().endswith((".png", ".jpg", ".jpeg")):
            paths.append(p)
        else:
            paths.append(p)   # bare names: plists, screenshots, anything

rows = []
for p in paths:
    try:
        blobs = pngs_in(p)
    except Exception:
        continue
    for i, blob in enumerate(blobs):
        try:
            im = Image.open(io.BytesIO(blob))
            im.load()
        except Exception:
            continue
        a = np.asarray(im.convert("RGBA"))[:, :, 3]
        if a.shape[0] != a.shape[1]:
            continue
        n_partial = int(((a > 0) & (a < 255)).sum())
        if n_partial == 0:
            continue
        dig = hashlib.sha256(a.tobytes()).hexdigest()[:10]
        rows.append((p, i, a.shape[0], dig, a.sum() / 255.0 / a.size,
                     len(np.unique(a)), n_partial,
                     [int(a[0, 0]), int(a[0, -1]), int(a[-1, 0]), int(a[-1, -1])]))

print("=== masked square images found under icon-check ===")
for p, i, size, dig, area, lv, np_, corners in rows:
    print("  %-56s%s %4dpx  mask %s  area %.4f  levels %3d  partial %5d  corners %s"
          % (p, (" #%d" % i) if i else "   ", size, dig, area, lv, np_, corners))

print("\n=== grouping by mask hash ===")
g = {}
for r in rows:
    g.setdefault((r[2], r[3]), []).append(r)
for (size, dig), items in sorted(g.items(), key=lambda kv: -len(kv[1])):
    print("  %4dpx  %s  %2d files: %s" % (size, dig, len(items),
          "; ".join(sorted({os.path.basename(x[0]) + ("#%d" % x[1] if x[1] else "") for x in items}))))
print("\n  %d masked square images, %d distinct masks" % (len(rows), len(g)))
