import numpy as np
from PIL import Image

sh = np.asarray(Image.open("image-2.png").convert("RGBA")).astype(np.float32)
alpha = sh[..., 3] / 255.0
S = sh[..., :3] * alpha[..., None] + 255.0 * (1 - alpha[..., None])
cand = np.asarray(Image.open("official-resampled-354.png").convert("RGB")).astype(np.float32)

d = np.abs(cand - S).max(axis=2)
sel = alpha > 0.5

B = 32
print("block max/mean diff (max over channel), blocks of %d px" % B)
rows = []
for by in range(0, 354, B):
    cells = []
    for bx in range(0, 354, B):
        m = sel[by:by+B, bx:bx+B]
        if m.sum() < 100:
            cells.append("  --  ")
            continue
        blk = d[by:by+B, bx:bx+B][m]
        cells.append("%2d/%3d" % (int(np.median(blk)), int(blk.max())))
    rows.append("y%3d " % by + " ".join(cells))
print("\n".join(rows))

# where is the biggest sustained difference?
worst = None
for by in range(0, 354 - B, 8):
    for bx in range(0, 354 - B, 8):
        m = sel[by:by+B, bx:bx+B]
        if m.sum() < 400:
            continue
        v = d[by:by+B, bx:bx+B][m].mean()
        if worst is None or v > worst[0]:
            worst = (v, bx, by)
print("worst 32x32 block mean diff %.2f at (x=%d,y=%d)" % worst)

# star masks IoU under the fitted mapping
def star_mask_rgb(rgb, frame_alpha=None, thr=25):
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    m = sat > thr
    if frame_alpha is not None:
        m &= frame_alpha > 0.5
    return m
sm = star_mask_rgb(S, alpha)
cm = star_mask_rgb(cand)
print("star-mask IoU shared vs official(resampled): %.4f" % ((sm & cm).sum() / (sm | cm).sum()))

# check the shared image's colour content outside the star (should be white bg + nothing)
bg = (alpha > 0.5) & (~sm)
print("background pixels: %d, mean RGB %s" % (bg.sum(), S[bg].mean(axis=0).round(1)))
print("background max saturation: %d" % (np.ptp(S[bg], axis=1).max() if bg.sum() else -1))
