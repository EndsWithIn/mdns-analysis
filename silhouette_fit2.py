import numpy as np
from PIL import Image

def load(path):
    a = np.asarray(Image.open(path).convert("RGBA")).astype(np.float32)
    al = a[..., 3] / 255.0
    rgb = a[..., :3] * al[..., None] + 255.0 * (1 - al[..., None])
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    return al, sat > 40

def tips(mask, name):
    ys, xs = np.nonzero(mask)
    top = (ys.min(), xs[ys == ys.min()].mean())
    bot = (ys.max(), xs[ys == ys.max()].mean())
    left = (ys[xs == xs.min()].mean(), xs.min())
    right = (ys[xs == xs.max()].mean(), xs.max())
    print("%-9s top=(%.1f,%.1f) left=(%.1f,%.1f) bottom=(%.1f,%.1f) right=(%.1f,%.1f)" %
          (name, top[1], top[0], left[1], left[0], bot[1], bot[0], right[1], right[0]))
    return dict(top=top, left=left, bottom=bot, right=right)

sa, sm = load("image-2.png")
oa, om = load("official-1024.png")
s = tips(sm, "supplied")
o = tips(om, "master")

# fit using the two tips that are not clipped in the supplied image: top and left
kx = (s["top"][1] - s["left"][1]) / (o["top"][1] - o["left"][1])
ky = (s["top"][0] - s["left"][0]) / (o["top"][0] - o["left"][0])
k = (kx + ky) / 2
dx = s["top"][1] - k * o["top"][1]
dy = s["top"][0] - k * o["top"][0]
print("\nscale from tips: kx=%.4f ky=%.4f -> k=%.4f" % (kx, ky, k))
print("offset: supplied = %.4f*master + (%.2f, %.2f)" % (k, dx, dy))
print("master crop visible in the supplied 354px frame: x %.1f..%.1f, y %.1f..%.1f of 1024" %
      (-dx / k, (354 - dx) / k, -dy / k, (354 - dy) / k))
print("so the frame is %.1f%% of the master width, anchored %.1f%% in" % (100 * 354 / (1024 * k), 100 * (-dx / k) / 1024))
print("predicted right tip in frame coords x=%.1f (frame is 354 -> clipped by %.1f px)" %
      (k * o["right"][1] + dx, k * o["right"][1] + dx - 354))
print("predicted bottom tip y=%.1f (clipped by %.1f px)" % (k * o["bottom"][0] + dy, k * o["bottom"][0] + dy - 354))

# warp master silhouette into the supplied frame and score, ignoring the 2 clipped edges
H = W = 354
ys, xs = np.nonzero(om)
X = np.round(k * xs + dx).astype(int)
Y = np.round(k * ys + dy).astype(int)
ok = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
proj = np.zeros((H, W), bool)
proj[Y[ok], X[ok]] = True
keep = np.zeros((H, W), bool)
keep[:, :340] = True
keep[:340, :] = True
i = (proj & sm & keep).sum()
u = ((proj | sm) & keep).sum()
print("\nsilhouette IoU inside the unclipped region: %.4f" % (i / u))
print("master pixels landing outside the frame: %.1f%%" % (100 * (~ok).mean()))

# same comparison against the app-store masters at other sizes, to see the fit quality by size
for name in ("official-512.jpg",):
    try:
        a2 = np.asarray(Image.open(name).convert("RGB")).astype(np.float32)
        print("%s loaded %s" % (name, a2.shape))
    except Exception as exc:
        print("skip", name, exc)
