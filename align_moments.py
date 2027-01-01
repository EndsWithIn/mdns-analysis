import numpy as np
from PIL import Image

def star_mask(path, sat_thresh=25, alpha_thresh=128):
    a = np.asarray(Image.open(path).convert("RGBA")).astype(np.int16)
    rgb = a[..., :3]
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    m = (sat > sat_thresh) & (a[..., 3] > alpha_thresh)
    return rgb.astype(np.float32), m

def moments(m):
    ys, xs = np.nonzero(m)
    w = m.sum()
    cx, cy = xs.mean(), ys.mean()
    cov = np.cov(np.vstack([xs - cx, ys - cy]))
    return w, (cx, cy), cov

sRGB, sM = star_mask("image-2.png")
oRGB, oM = star_mask("official-1024.png")
ws, cs, Cs = moments(sM)
wo, co, Co = moments(oM)
s = np.sqrt(ws / wo)
print("shared centroid (%.2f, %.2f) area %d" % (cs[0], cs[1], ws))
print("official centroid (%.2f, %.2f) area %d" % (co[0], co[1], wo))
print("scale from area = %.4f  (equivalent full icon = %.1f px)" % (s, 1024 * s))

dx = cs[0] - s * co[0]
dy = cs[1] - s * co[1]
print("shared = %.4f * official + (%.2f, %.2f)" % (s, dx, dy))

# project official mask into shared frame and measure IoU
H, W = sM.shape
oy, ox = np.nonzero(oM)
px = np.round(s * ox + dx).astype(int)
py = np.round(s * oy + dy).astype(int)
ok = (px >= 0) & (px < W) & (py >= 0) & (py < H)
proj = np.zeros_like(sM)
proj[py[ok], px[ok]] = True
inter = (proj & sM).sum()
union = (proj | sM).sum()
print("mask IoU = %.4f (shared area %d, projected %d)" % (inter / union, ws, proj.sum()))
outside = (~ok).sum()
print("official mask pixels falling outside shared frame: %d of %d (%.1f%%)" %
      (outside, len(ox), 100.0 * outside / len(ox)))

# colour comparison at aligned overlap
rf = np.asarray(Image.open("official-1024.png").convert("RGB")).astype(np.float32)
a_full = np.asarray(Image.open("image-2.png").convert("RGBA")).astype(np.float32)
alpha = a_full[..., 3] / 255.0
cand = np.zeros((H, W, 3), np.float32)
cand[py[ok], px[ok]] = rf[oy[ok], ox[ok]]
fill = np.zeros((H, W), bool)
fill[py[ok], px[ok]] = True
sh_s = a_full[..., :3] * alpha[..., None] + 255.0 * (1 - alpha[..., None])
sel = fill & (sM | (alpha > 0.99))
d = np.abs(cand - sh_s)[sel]
print("aligned colour diff: mean %.2f / 255, median %.1f, p95 %.1f, 95th pct of max-channel %.1f" %
      (d.mean(), np.median(d), np.percentile(d, 95), np.percentile(d.max(axis=1), 95)))
print("pixels within +/-8/255: %.1f%%" % (100.0 * (d.max(axis=1) <= 8).mean()))
print("pixels within +/-16/255: %.1f%%" % (100.0 * (d.max(axis=1) <= 16).mean()))
