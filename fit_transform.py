import numpy as np
from PIL import Image

sh = Image.open("image-2.png").convert("RGBA")
of = Image.open("official-1024.png").convert("RGB")
A = np.asarray(sh).astype(np.float32)
B = np.asarray(of).astype(np.float32)

alpha = A[..., 3]
ys, xs = np.nonzero(alpha == 255)
print("opaque pixels:", len(ys))

rng = np.random.default_rng(7)
idx = rng.choice(len(ys), 4000, replace=False)
sy = ys[idx].astype(np.float32)
sx = xs[idx].astype(np.float32)
target = A[sy.astype(int), sx.astype(int), :3]

H, W = B.shape[:2]
def sample(s, dx, dy):
    ox = s * sx + dx
    oy = s * sy + dy
    ok = (ox >= 0) & (ox <= W - 1) & (oy >= 0) & (oy <= H - 1)
    x0 = np.floor(ox).astype(int); y0 = np.floor(oy).astype(int)
    x1 = np.clip(x0 + 1, 0, W - 1); y1 = np.clip(y0 + 1, 0, H - 1)
    x0 = np.clip(x0, 0, W - 1); y0 = np.clip(y0, 0, H - 1)
    fx = (ox - x0)[:, None]; fy = (oy - y0)[:, None]
    top = B[y0, x0] * (1 - fx) + B[y0, x1] * fx
    bot = B[y1, x0] * (1 - fx) + B[y1, x1] * fx
    return top * (1 - fy) + bot * fy, ok

best = None
for s in np.arange(2.2, 2.85, 0.02):
    for dx in np.arange(-15, 16, 3):
        for dy in np.arange(-15, 16, 3):
            v, ok = sample(s, dx, dy)
            if ok.sum() < len(ok) * 0.9:
                continue
            err = np.abs(v[ok] - target[ok]).mean()
            if best is None or err < best[0]:
                best = (err, s, dx, dy, ok.mean())
print("coarse best:", best)

e, s, dx, dy, cov = best
for s2 in np.arange(s - 0.02, s + 0.021, 0.004):
    for dx2 in np.arange(dx - 3, dx + 3.1, 0.5):
        for dy2 in np.arange(dy - 3, dy + 3.1, 0.5):
            v, ok = sample(s2, dx2, dy2)
            if ok.sum() < len(ok) * 0.9:
                continue
            err = np.abs(v[ok] - target[ok]).mean()
            if err < e:
                e, s, dx, dy = err, s2, dx2, dy2
print("refined: meanAbsErr=%.3f scale=%.4f dx=%.3f dy=%.3f coverage=%.3f" % (e, s, dx, dy, cov))
np.save("fit.npy", np.array([e, s, dx, dy]))
print("shared(0,0) -> official(%.1f, %.1f); shared(354,354) -> official(%.1f, %.1f)" % (dx, dy, s * 354 + dx, s * 354 + dy))
