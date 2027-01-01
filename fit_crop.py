import numpy as np
from PIL import Image

sh = np.asarray(Image.open("image-2.png").convert("RGBA")).astype(np.float32)
alpha = sh[..., 3] / 255.0
S = sh[..., :3] * alpha[..., None] + 255.0 * (1 - alpha[..., None])
of_img = Image.open("official-1024.png").convert("RGB")

# Fit: shared = resize(official.crop(x0,y0,x0+sz,y0+sz), 354)
best = None
for sz in range(800, 820):
    for x0 in range(-8, 9):
        for y0 in range(-8, 9):
            cand = np.asarray(of_img.crop((x0, y0, x0 + sz, y0 + sz)).resize((354, 354), Image.LANCZOS)).astype(np.float32)
            err = np.abs(cand - S)[alpha > 0.5].mean()
            if best is None or err < best[0]:
                best = (err, sz, x0, y0)
err, sz, x0, y0 = best
print("coarse: err=%.3f crop=(%d,%d)+%d" % (err, x0, y0, sz))

finer = None
for s2 in np.arange(sz - 1.5, sz + 1.51, 0.25):
    for a0 in np.arange(x0 - 1.5, x0 + 1.51, 0.25):
        for b0 in np.arange(y0 - 1.5, y0 + 1.51, 0.25):
            cand = np.asarray(of_img.crop((a0, b0, a0 + s2, b0 + s2)).resize((354, 354), Image.LANCZOS)).astype(np.float32)
            e = np.abs(cand - S)[alpha > 0.5].mean()
            if finer is None or e < finer[0]:
                finer = (e, s2, a0, b0, cand)
e, s2, a0, b0, cand = finer
print("fine: meanAbsErr=%.3f  crop=(%.2f,%.2f) size=%.2f  -> scale %.5f px shared per px official" %
      (e, a0, b0, s2, 354.0 / s2))

d = np.abs(cand - S)
sel = alpha > 0.5
print("median diff %.1f  p90 %.1f  p99 %.1f  max %.0f" %
      (np.median(d[sel]), np.percentile(d[sel], 90), np.percentile(d[sel], 99), d[sel].max()))
print("share of covered pixels with max-channel diff <= 4: %.1f%% ; <= 8: %.1f%% ; <= 16: %.1f%%" % (
    100 * (d.max(axis=2)[sel] <= 4).mean(), 100 * (d.max(axis=2)[sel] <= 8).mean(), 100 * (d.max(axis=2)[sel] <= 16).mean()))
print("fully identical pixels (all channels): %.1f%%" % (100 * (d.max(axis=2)[sel] == 0).mean()))

Image.fromarray(np.clip(cand, 0, 255).astype(np.uint8)).save("official-resampled-354.png")
hm = np.clip(d.max(axis=2) * 6, 0, 255).astype(np.uint8)
Image.fromarray(hm).save("diff-heatmap-x6.png")
# side by side at 354
sbs = Image.new("RGB", (354 * 3 + 16, 354), "white")
sbs.paste(Image.fromarray(np.clip(S, 0, 255).astype(np.uint8)), (0, 0))
sbs.paste(Image.fromarray(np.clip(cand, 0, 255).astype(np.uint8)), (354 + 8, 0))
sbs.paste(Image.fromarray(hm).convert("RGB"), (2 * (354 + 8), 0))
sbs.save("compare-columns.png")
np.save("crop_fit.npy", np.array([e, s2, a0, b0]))
