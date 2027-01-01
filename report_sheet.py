import numpy as np
from PIL import Image, ImageDraw

sh = np.asarray(Image.open("image-2.png").convert("RGBA")).astype(np.float32)
a = sh[..., 3] / 255.0
S = sh[..., :3] * a[..., None] + 255.0 * (1 - a[..., None])
matched = np.asarray(Image.open("official-resampled-354.png").convert("RGB")).astype(np.float32)
d = np.abs(matched - S).max(axis=2)
heat = np.zeros((354, 354, 3), np.float32)
heat[..., 0] = np.clip(d * 8, 0, 255)
heat[..., 1] = np.clip(d * 2, 0, 90)

T = 354
pad = 12
label = 22
W = T * 3 + pad * 4
H = T + pad * 2 + label
sheet = Image.new("RGB", (W, H), "white")
dr = ImageDraw.Draw(sheet)
tiles = [("supplied 354x354", S), ("official icon, zoom-matched", matched), ("difference x8", heat)]
for i, (name, arr) in enumerate(tiles):
    x = pad + i * (T + pad)
    sheet.paste(Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)), (x, pad + label))
    dr.text((x + 2, 6), name, fill=(30, 30, 30))
sheet.save("icon-match-report.png")

sel = a > 0.5
print("report saved: icon-match-report.png  %dx%d" % sheet.size)
print("median |diff| inside frame: %.1f/255" % np.median(d[sel]))
