import numpy as np
from PIL import Image, ImageDraw

# master store asset
master = Image.open("official-1024.png").convert("RGB")

# hypothesis: icon rendered at 450x450 px with the iOS rounded mask, then the
# top-left 354x354 of it was taken, then archived as a UIImage
SRC = 450
rebuilt = master.resize((SRC, SRC), Image.LANCZOS).crop((0, 0, 354, 354))
rb = np.asarray(rebuilt).astype(np.float32)

sh = np.asarray(Image.open("image-2.png").convert("RGBA")).astype(np.float32)
a = sh[..., 3] / 255.0
supplied = sh[..., :3] * a[..., None] + 255.0 * (1 - a[..., None])

sel = a > 0.5
d = np.abs(rb - supplied).max(axis=2)
print("reconstruction from the 1024 store asset at %dpx, top-left 354 crop:" % SRC)
print("  median |diff| %.1f/255   mean %.2f   p90 %.1f   p99 %.1f" %
      (np.median(d[sel]), d[sel].mean(), np.percentile(d[sel], 90), np.percentile(d[sel], 99)))
print("  share of pixels within 4/255: %.1f%%   within 8/255: %.1f%%" %
      (100 * (d[sel] <= 4).mean(), 100 * (d[sel] <= 8).mean()))

# geometry checks that pin the 450 px source width
al = sh[..., 3]
def span(vec):
    on = np.nonzero(vec > 127)[0]
    return (int(on[0]), int(on[-1])) if len(on) else (None, None)
r0 = span(al[0]); c0 = span(al[:, 0])
print("  opaque span on row 0: %s  -> implied source width %s" % (r0, r0[0] + r0[1]))
print("  opaque span on col 0: %s  -> implied source width %s" % (c0, c0[0] + c0[1]))
print("  alpha at the four frame corners TL=%d TR=%d BL=%d BR=%d" %
      (al[0, 0], al[0, -1], al[-1, 0], al[-1, -1]))
print("  right edge mean alpha %.1f, bottom edge mean alpha %.1f (hard cut = 255)" %
      (al[:, -1].mean(), al[-1].mean()))
print("  scale versus 1024 master: %.4f (450/1024 = %.4f)" % (354 / 805.0, 450 / 1024))

# build the masked 450px source for the report
mask = Image.new("L", (SRC, SRC), 0)
md = ImageDraw.Draw(mask)
md.rounded_rectangle([0, 0, SRC - 1, SRC - 1], radius=r0[0], fill=255)
srcc = master.resize((SRC, SRC), Image.LANCZOS).convert("RGBA")
srcc.putalpha(mask)
srcc.save("reconstructed-source-450.png")

T, pad, lab = 354, 14, 20
sheet = Image.new("RGB", (T * 3 + pad * 4, T + pad * 2 + lab), (250, 250, 250))
dr = ImageDraw.Draw(sheet)
tiles = [("supplied 354x354", np.clip(supplied, 0, 255).astype(np.uint8)),
         ("450px icon, top-left crop", np.clip(rb, 0, 255).astype(np.uint8)),
         ("difference x8", np.stack([np.clip(d * 8, 0, 255)] * 3, axis=2).astype(np.uint8))]
for i, (name, arr) in enumerate(tiles):
    x = pad + i * (T + pad)
    sheet.paste(Image.fromarray(arr), (x, pad + lab))
    dr.text((x + 2, 5), name, fill=(25, 25, 25))
sheet.save("icon-provenance-report.png")
print("saved reconstructed-source-450.png and icon-provenance-report.png")
