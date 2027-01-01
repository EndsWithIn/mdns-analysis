from PIL import Image
import numpy as np

sh = Image.open("image-2.png").convert("RGBA")
of = Image.open("official-1024.png").convert("RGB")
print("shared", sh.size, "official", of.size)

a = np.asarray(sh)
print("alpha min/max:", a[..., 3].min(), a[..., 3].max(), "unique:", np.unique(a[..., 3])[:5])
print("shared corners:", a[0, 0], a[0, -1], a[-1, 0], a[-1, -1])
rgb = a[..., :3].astype(int)
print("shared center px:", rgb[177, 177], " top-middle:", rgb[3, 177], " bottom-middle:", rgb[-4, 177])

b = np.asarray(of).astype(int)
print("official corners:", b[0, 0], b[0, -1], b[-1, 0], b[-1, -1])
print("official center px:", b[512, 512], " top-middle:", b[3, 512], " bottom-middle:", b[-4, 512])

# saturation / non-white mask to get star bbox in official
mx = b.max(axis=2)
mn = b.min(axis=2)
sat = mx - mn
mask = (sat > 25) & (mx < 250)
ys, xs = np.nonzero(mask)
print("official star bbox x %d..%d  y %d..%d (of 1024)" % (xs.min(), xs.max(), ys.min(), ys.max()))
# extent of coloured pixels in shared
csat = rgb.max(axis=2) - rgb.min(axis=2)
cmask = csat > 25
cys, cxs = np.nonzero(cmask)
print("shared star bbox x %d..%d y %d..%d (of 354)" % (cxs.min(), cxs.max(), cys.min(), cys.max()))

# how much of official is the near-white background?
print("official white-ish fraction: %.3f" % ((b.min(axis=2) > 250).mean()))
print("shared white-ish fraction: %.3f" % ((rgb.min(axis=2) > 250).mean()))
