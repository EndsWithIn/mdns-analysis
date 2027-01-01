"""Sanity-check the geometry of the 450 px mask before fitting render scale."""

import numpy as np
from PIL import Image

for name, path in (("450", "icon-check/root/aeg-ecohome-app-icon.png"),
                   ("354", "image-2.png")):
    A = np.asarray(Image.open(path).convert("RGBA"))[:, :, 3]
    H, W = A.shape
    print("\n=== %s  %dx%d ===" % (name, W, H))
    print("  corners TL/TR/BL/BR:", A[0, 0], A[0, -1], A[-1, 0], A[-1, -1])
    print("  row 0   first 6 :", A[0, :6].tolist(), "  last 6:", A[0, -6:].tolist())
    print("  row mid %3d first 6 :" % (H // 2), A[H // 2, :6].tolist())
    # opaque spans along the two edges
    for label, vec in (("row 0   (top edge, x)", A[0, :]), ("row mid (x)", A[H // 2, :]),
                       ("col 0   (left edge, y)", A[:, 0]), ("col mid (y)", A[:, W // 2])):
        idx = np.nonzero(vec >= 127.5)[0]
        span = (int(idx[0]), int(idx[-1]), len(idx)) if len(idx) else None
        print("  %-24s >=50%% alpha span (first, last, count): %s" % (label, span))
    # where are partial pixels concentrated?
    part = (A > 0) & (A < 255)
    ys, xs = np.nonzero(part)
    print("  partial px: %d   y range %d-%d   x range %d-%d"
          % (part.sum(), ys.min(), ys.max(), xs.min(), xs.max()))
    print("  partial px by band: rows 0-40 %d, 40-200 %d, 200-250 %d, 250-410 %d, 410-450 %d"
          % (part[:40].sum(), part[40:200].sum(), part[200:250].sum(),
             part[250:410].sum(), part[410:].sum()))
    # straight-edge transition width: how many partial px per row on the left edge
    widths = []
    for y in range(H // 2 - 30, H // 2 + 30):
        row = A[y, :12]
        widths.append(int(((row > 0) & (row < 255)).sum()))
    print("  left-edge partial-px per row (60 rows around middle): mean %.2f  max %d  values %s"
          % (np.mean(widths), max(widths), sorted(set(widths))))
