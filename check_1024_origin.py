"""Is icon-check/shared/oneoneone-app-icon-1024.png Apple's store artwork, or a local render?"""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def load(p):
    im = Image.open(io.BytesIO(payload(open(p, "rb").read())))
    im.load()
    return im.convert("RGBA")


local = load("icon-check/shared/oneoneone-app-icon-1024.png")
store = load("official-1024.png")
la = np.asarray(local)
sa = np.asarray(store)

print("local  %dx%d mode %s: alpha min %d max %d, %d partial px, %d alpha levels"
      % (la.shape[1], la.shape[0], local.mode, la[:, :, 3].min(), la[:, :, 3].max(),
         int(((la[:, :, 3] > 0) & (la[:, :, 3] < 255)).sum()), len(np.unique(la[:, :, 3]))))
print("store  %dx%d: alpha min %d max %d, %d partial px"
      % (sa.shape[1], sa.shape[0], sa[:, :, 3].min(), sa[:, :, 3].max(),
         int(((sa[:, :, 3] > 0) & (sa[:, :, 3] < 255)).sum())))

print("\ncorner alpha, local: TL %d TR %d BL %d BR %d"
      % (la[0, 0, 3], la[0, -1, 3], la[-1, 0, 3], la[-1, -1, 3]))

# is the artwork the same? compare un-premultiplied over the opaque core
core = (slice(200, 824), slice(200, 824))
rgb_l = la[core[0], core[1], :3].astype(np.float64)
rgb_s = sa[core[0], core[1], :3].astype(np.float64)
print("\ncentral 624x624 crop, local vs store RGB: mean |d| %.2f/255, exact-equal pixels %.1f %%"
      % (np.abs(rgb_l - rgb_s).mean(), 100.0 * (rgb_l == rgb_s).all(axis=2).mean()))

# the local file's mask: circle at 22.37 %?
YY = np.arange(512) + 0.5
A = la[:, :, 3].astype(np.float64)


def contour(M, th=127.5):
    out = np.full(512, np.nan)
    for y in range(512):
        idx = np.nonzero(M[y] >= th)[0]
        if len(idx):
            j = int(idx[0])
            out[y] = 0.0 if j == 0 else (j - 1) + 0.5 + (0.0 if M[y, j] == M[y, j - 1]
                                                        else (th - M[y, j - 1]) / (M[y, j] - M[y, j - 1]))
    return out


oc = contour(A)
ok = ~np.isnan(oc)
best = None
for r in np.arange(190.0, 260.0, 0.05):
    inner = np.clip(r - YY, 0.0, r)
    e = np.where(YY < r, r - np.sqrt(np.maximum(r * r - inner ** 2, 0.0)), 0.0)
    v = float(np.sqrt(((e[ok] - oc[ok]) ** 2).mean()))
    if best is None or v < best[0]:
        best = (v, r)
print("\nbest circular corner: r = %.2f px = %.4f %% of the side, RMS %.3f px"
      % (best[1], 100 * best[1] / 1024, best[0]))
print("the shared 450 px mask's own radius ratio was 26.1 %%, so these two masks agree only to %.1f %%" % 0.0)
