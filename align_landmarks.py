import numpy as np
from PIL import Image

def masks(path):
    im = Image.open(path)
    a = np.asarray(im.convert("RGBA")).astype(np.int16)
    rgb = a[..., :3]
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    col = (sat > 40) & (a[..., 3] > 200)
    return rgb, col

def landmarks(col, name):
    ys, xs = np.nonzero(col)
    top = ys.min()
    topx = xs[ys <= top + 1].mean()
    left = xs.min()
    lefty = ys[xs <= left + 1].mean()
    print("%s: n=%d topTip=(%.1f,%.1f) leftTip=(%.1f,%.1f) bbox x%d..%d y%d..%d" %
          (name, len(ys), topx, top, lefty, left, xs.min(), xs.max(), ys.min(), ys.max()))
    return (lefty, left), (topx, top)

_, sco = masks("image-2.png")
_, oco = masks("official-1024.png")
sL, sT = landmarks(sco, "shared")
oL, oT = landmarks(oco, "official")

import math
ds = math.dist(sL, sT)
do = math.dist(oL, oT)
s = ds / do
print("tip distance shared=%.3f official=%.3f scale(shared/official)=%.4f" % (ds, do, s))
print("offset: shared = s*official + (dx,dy)")
dx = sL[0] - s * oL[0]
dy = sL[1] - s * oL[1]
print("dx=%.3f dy=%.3f -> official(0,0) maps to (%.2f,%.2f); official(1024,1024) -> (%.2f,%.2f)" %
      (dx, dy, dx, dy, s*1024+dx, s*1024+dy))
print("official star area=%d shared star area=%d  ratio=%.3f (scale^2=%.3f)" %
      (oco.sum(), sco.sum(), sco.sum()/oco.sum(), s*s))
np.save("fit2.npy", np.array([s, dx, dy]))
