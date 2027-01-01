import numpy as np
from PIL import Image

sh = Image.open("image-2.png")
of = Image.open("official-1024.png").convert("RGB")
A = np.asarray(sh).astype(np.float32)
alpha = A[..., 3] / 255.0
S = A[..., :3]

best = None
for size in range(800, 816):
    for cx in range(-3, 4):
        for cy in range(-2, 5):
            box = (cx, cy, cx + size, cy + size)
            for name, filt in (("bilinear", Image.BILINEAR), ("bicubic", Image.BICUBIC),
                               ("lanczos", Image.LANCZOS), ("box", Image.BOX)):
                cand = np.asarray(of.crop(box).resize((354, 354), filt)).astype(np.float32)
                # composite over white, as the icon is opaque white-backed
                comp = cand * alpha[..., None] + 255.0 * (1 - alpha[..., None])
                err = np.abs(comp - S)[alpha > 0.99]
                m = err.mean()
                if best is None or m < best[0]:
                    best = (m, size, cx, cy, name, comp, cand)
m, size, cx, cy, name, comp, cand = best

d = np.abs(comp - S)
mask = alpha > 0.99
print("BEST crop=(%d,%d,%d,%d) size=%d filter=%s" % (cx, cy, cx + size, cy + size, size, name))
print("meanAbsDiff=%.3f  maxDiff=%.0f  p99=%.1f  (0..255, opaque pixels)" %
      (d[mask].mean(), d[mask].max(), np.percentile(d[mask], 99)))
print("pixels with any channel diff > 8: %d of %d (%.3f%%)" %
      ((d[mask].max(axis=1) > 8).sum(), mask.sum(), 100.0 * (d[mask].max(axis=1) > 8).mean()))
print("exact-equal opaque pixels (all channels): %.3f%%" % (100.0 * (d[mask].max(axis=1) == 0).mean()))

Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8)).save("aligned-shared-1024.png")
amp = np.clip(d * 12, 0, 255).astype(np.uint8)
Image.fromarray(amp).save("diff-x12.png")

side = Image.new("RGB", (1024, 512), "white")
side.paste(of.resize((512, 512), Image.LANCZOS), (0, 0))
side.paste(Image.fromarray(np.clip(comp, 0, 255).astype(np.uint8)).resize((512, 512), Image.LANCZOS), (512, 0))
side.save("side-by-side.png")

print("official corners of the crop (%d,%d)-(%d,%d) vs image 1024" % (cx, cy, cx + size, cy + size))
print("shared opaque coverage: %.1f%% of frame" % (100.0 * (alpha > 0.5).mean()))
