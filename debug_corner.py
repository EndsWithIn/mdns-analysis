"""Print observed vs model corner profiles side by side, to find the discrepancy."""

import numpy as np
from PIL import Image

A = np.asarray(Image.open("icon-check/root/aeg-ecohome-app-icon.png").convert("RGBA"))[:, :, 3].astype(float)


def obs_profile(A, rows):
    out = np.full(rows, np.nan)
    for y in range(rows):
        row = A[y]
        idx = np.nonzero(row >= 127.5)[0]
        if len(idx) == 0:
            continue
        j = int(idx[0])
        if j == 0:
            out[y] = 0.0
        else:
            a, b = row[j - 1], row[j]
            out[y] = (j - 1) + 0.5 + ((127.5 - a) / (b - a) if b != a else 0.0)
    return out


o = obs_profile(A, 225)
print("observed, left-edge 50%% contour (x of first opaque px per row):")
for y in list(range(0, 12)) + [20, 40, 60, 80, 100, 120, 126, 128, 129, 130, 131, 140, 180, 200, 224]:
    print("   row %3d : %.2f" % (y, o[y]))

print("\nrow 0 alpha around the transition (x = 120..140):")
print("  ", A[0, 120:141].astype(int).tolist())
print("col 0 alpha around the transition (y = 122..136):")
print("  ", A[122:137, 0].astype(int).tolist())

# what does the alpha look like along row 0 across the whole width?
r = A[0].astype(int)
print("\nrow 0: number of px with alpha 0 / partial / 255:",
      int((r == 0).sum()), int(((r > 0) & (r < 255)).sum()), int((r == 255).sum()))
print("row 0: first partial x =", int(np.nonzero((r > 0) & (r < 255))[0].min()),
      "  first 255 x =", int(np.nonzero(r == 255)[0].min()),
      "  last 255 x =", int(np.nonzero(r == 255)[0].max()),
      "  last partial x =", int(np.nonzero((r > 0) & (r < 255))[0].max()))

c = A[:, 225].astype(int)
print("\ncol 225 (vertical centre): first partial y =", int(np.nonzero((c > 0) & (c < 255))[0].min()),
      "  first 255 y =", int(np.nonzero(c == 255)[0].min()))

# The corner tangent point: where does the contour actually leave x=0?
print("\nshape of the left-edge contour, row: x   (every 5th row, rows 100-140)")
print("   " + ", ".join("%d:%.1f" % (y, o[y]) for y in range(100, 141, 5)))
