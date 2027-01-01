import numpy as np
from PIL import Image

def star(path):
    im = Image.open(path).convert("RGBA")
    a = np.asarray(im).astype(np.float32)
    al = a[..., 3] / 255.0
    rgb = a[..., :3] * al[..., None] + 255.0 * (1 - al[..., None])
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    return rgb, sat > 40, al

S, sM, alpha = star("image-2.png")
_, oM, _ = star("official-1024.png")

H, W = sM.shape
ys, xs = np.nonzero(oM)
oy0, oy1, ox0, ox1 = ys.min(), ys.max(), xs.min(), xs.max()
sy, sx = np.nonzero(sM)
print("master star bbox x %d..%d (w %d)  y %d..%d (h %d)" % (ox0, ox1, ox1-ox0+1, oy0, oy1, oy1-oy0+1))
print("supplied star bbox x %d..%d (w %d)  y %d..%d (h %d)" % (sx.min(), sx.max(), sx.max()-sx.min()+1,
                                                              sy.min(), sy.max(), sy.max()-sy.min()+1))

best = None
for k in np.arange(0.55, 0.95, 0.01):
    px = np.round(xs * k).astype(int); py = np.round(ys * k).astype(int)
    for dx in range(0, 240, 4):
        for dy in range(0, 240, 4):
            X = px + dx; Y = py + dy
            ok = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
            proj = np.zeros_like(sM)
            proj[Y[ok], X[ok]] = True
            # IoU measured only inside the frame after clipping, joining both directions
            i = (proj & sM).sum(); u = (proj | sM).sum()
            iou = i / u
            clipped = (~ok).sum() / len(xs)
            score = iou - 0.5 * clipped
            if best is None or score > best[0]:
                best = (score, k, dx, dy, iou, clipped, proj)
score, k, dx, dy, iou, clipped, proj = best
print("coarse best: scale=%.2f dx=%d dy=%d IoU=%.4f clipped=%.3f" % (k, dx, dy, iou, clipped))

fine = None
for k2 in np.arange(k - 0.012, k + 0.0121, 0.002):
    px = xs * k2; py = ys * k2
    for dx2 in np.arange(dx - 4, dx + 4.1, 1):
        for dy2 in np.arange(dy - 4, dy + 4.1, 1):
            X = np.round(px + dx2).astype(int); Y = np.round(py + dy2).astype(int)
            ok = (X >= 0) & (X < W) & (Y >= 0) & (Y < H)
            p2 = np.zeros_like(sM); p2[Y[ok], X[ok]] = True
            i = (p2 & sM).sum(); u = (p2 | sM).sum()
            iou2 = i / u; cl = (~ok).sum() / len(xs)
            sc = iou2 - 0.5 * cl
            if fine is None or sc > fine[0]:
                fine = (sc, k2, dx2, dy2, iou2, cl, p2)
sc, k, dx, dy, iou, clipped, proj = fine
print("fine:  scale=%.4f dx=%.1f dy=%.1f  IoU=%.4f  master pixels out of frame=%.1f%%" % (k, dx, dy, iou, 100*clipped))
print("=> crop of master: x %.1f..%.1f, y %.1f..%.1f (%.1f x %.1f px of 1024)" %
      ((-dx)/k, (W-dx)/k, (-dy)/k, (H-dy)/k, W/k, H/k))
print("   full icon implied by crop: 354 px covers %.1f of master -> master icon = %.0f px at this scale" % (W/k, 1024*k))
print("   IoU of silhouettes: %.4f" % iou)

# corner geometry of the supplied alpha mask
def corner_profile(al):
    row = al[0]
    on = np.nonzero(row > 127)[0]
    col = al[:, 0]
    on2 = np.nonzero(col > 127)[0]
    return (on[0] if len(on) else None), (on2[0] if len(on2) else None)
print("top-left corner: first opaque px in row0 at x=%s, in col0 at y=%s" % corner_profile(alpha))
# distance from corner along diagonal where alpha crosses 0.5
d = None
for r in range(0, 140):
    if alpha[r, r] > 127:
        d = r
        break
print("alpha>0.5 first at (r,r) with r=%s  -> diag distance %.2f px" % (d, d * 2**0.5))
for r in (60, 70, 80, 90):
    r0 = int(r / 2**0.5)
    print("   alpha along circle r=%d: %.2f" % (r, alpha[min(r0, H-1), min(r0, W-1)] / 255.0))
# how opaque are the right and bottom edges / corners
print("alpha at corners TL=%d TR=%d BL=%d BR=%d" % (alpha[0,0], alpha[0,W-1], alpha[H-1,0], alpha[H-1,W-1]))
print("alpha means: top row %.1f  bottom row %.1f  left col %.1f  right col %.1f" %
      (alpha[0].mean(), alpha[-1].mean(), alpha[:,0].mean(), alpha[:,-1].mean()))
