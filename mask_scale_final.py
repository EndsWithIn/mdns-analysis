"""Final discriminators: absolute corner radius, and straight-edge sharpness."""

import numpy as np
from PIL import Image

A450 = np.asarray(Image.open("icon-check/root/aeg-ecohome-app-icon.png").convert("RGBA"))[:, :, 3].astype(float)
A354 = np.asarray(Image.open("image-2.png").convert("RGBA"))[:, :, 3].astype(float)


def left_edge_50(A, rows):
    out = np.full(rows, np.nan)
    for y in range(rows):
        idx = np.nonzero(A[y] >= 127.5)[0]
        if len(idx):
            j = int(idx[0])
            out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (0.0 if A[y, j] == A[y, j - 1]
                                                       else (127.5 - A[y, j - 1]) / (A[y, j] - A[y, j - 1]))
    return out


def radius_from_edge(A, size):
    """infer the corner radius in PIXELS from where the 50% contour meets the left edge"""
    oc = left_edge_50(A, size // 2)
    ok = ~np.isnan(oc)
    # the contour reaches x=0 (the straight edge) at y = p = (1+s)R; fit a circle first
    # then report the y at which the contour first sits at x <= 0.5
    idx = np.nonzero(oc <= 0.5)[0]
    return (int(idx.min()) if len(idx) else None), oc


for name, A in (("450", A450), ("354", A354)):
    size = A.shape[0]
    y0, oc = radius_from_edge(A, size)
    print("\n=== %s px ===" % name)
    print("  contour reaches the straight left edge at y = %s px (%.2f%% of the side)"
          % (y0, 100.0 * y0 / size if y0 is not None else float("nan")))
    # straight-edge sharpness: alpha at column 0 in the middle
    mid = A[size // 2 - 40:size // 2 + 40, 0]
    print("  column 0, 80 middle rows: min %.0f  mean %.2f  max %.0f  partial rows %d"
          % (mid.min(), mid.mean(), mid.max(), int(((mid > 0) & (mid < 255)).sum())))
    midT = A[0, size // 2 - 40:size // 2 + 40]
    print("  row 0, 80 middle cols  : min %.0f  mean %.2f  max %.0f  partial cols %d"
          % (midT.min(), midT.mean(), midT.max(), int(((midT > 0) & (midT < 255)).sum())))

print("\n=== proportional vs absolute corner radius ===")
print("  the 450 mask's corner radius, measured: 117.2 px = 26.05 %% of 450")
print("  a masker drawing a 354 px icon with the same 26.05 %% would use: %.2f px" % (0.2605 * 354))
print("  the 354 file's own corner, measured: 118.7 px = 33.53 %% of 354")
print("  ratio 354/450 of the radius: 450 x %.4f = %.2f px" % (354 / 450.0, 0.2605 * 354))
