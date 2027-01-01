import numpy as np
from PIL import Image
from scipy import ndimage

sh = np.asarray(Image.open("image-2.png").convert("RGBA")).astype(np.float32)
a = sh[..., 3] / 255.0
S = sh[..., :3] * a[..., None] + 255.0 * (1 - a[..., None])
cand = np.asarray(Image.open("official-resampled-354.png").convert("RGB")).astype(np.float32)
d = np.abs(cand - S).max(axis=2)

# interior = well inside the star, away from its silhouette
sat = S.max(axis=2) - S.min(axis=2)
star = sat > 40
inner = ndimage.binary_erosion(star, iterations=6)
print("interior pixels:", int(inner.sum()))
print("interior diff: median %.2f  mean %.2f  p99 %.1f  max %.0f" %
      (np.median(d[inner]), d[inner].mean(), np.percentile(d[inner], 99), d[inner].max()))
print("  share <= 3/255: %.1f%%   <= 6/255: %.1f%%" %
      (100 * (d[inner] <= 3).mean(), 100 * (d[inner] <= 6).mean()))

# hue comparison on the interior, to catch a recoloured variant
import colorsys
def hsv(arr):
    m = arr.max(axis=2); mn = arr.min(axis=2)
    diff = (m - mn) + 1e-6
    h = np.zeros_like(m)
    r, g, b = arr[..., 0], arr[..., 1], arr[..., 2]
    idx = m == r; h[idx] = ((g - b)[idx] / diff[idx]) % 6
    idx = m == g; h[idx] = ((b - r)[idx] / diff[idx]) + 2
    idx = m == b; h[idx] = ((r - g)[idx] / diff[idx]) + 4
    return h * 60.0, (m - mn) / (m + 1e-6)

hS, sS = hsv(S)
hC, sC = hsv(cand)
dh = np.abs(hS - hC)
dh = np.minimum(dh, 360 - dh)[inner]
print("interior hue difference: median %.2f deg, p99 %.2f deg, max %.2f deg" %
      (np.median(dh), np.percentile(dh, 99), dh.max()))
print("interior saturation difference: median %.4f, p99 %.4f" %
      (np.median(np.abs(sS - sC)[inner]), np.percentile(np.abs(sS - sC)[inner], 99)))

# where the big diffs live
big = d > 24
print("pixels with max-channel diff > 24: %d (%.2f%% of image)" % (big.sum(), 100 * big.mean()))
print("  of those, share within 6 px of the star silhouette: %.1f%%" %
      (100 * (ndimage.binary_dilation(star, iterations=6) | ndimage.binary_dilation(~star, iterations=6))[big].mean()))
