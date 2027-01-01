import numpy as np
from PIL import Image

sh = np.asarray(Image.open("image-2.png").convert("RGBA")).astype(np.float32)
a = sh[..., 3] / 255.0
white = sh[..., :3] * a[..., None] + 255.0 * (1 - a[..., None])
Image.fromarray(white.astype(np.uint8)).save("shared-on-white.png")

of = Image.open("official-1024.png").convert("RGB").resize((354, 354), Image.LANCZOS)
pair = Image.new("RGB", (354 * 2 + 10, 354), "black")
pair.paste(Image.fromarray(white.astype(np.uint8)), (0, 0))
pair.paste(of, (364, 0))
pair.save("shared-vs-official-full.png")

# how far does the star's ink run past the frame in the shared image?
rgb = sh[..., :3]
sat = rgb.max(axis=2) - rgb.min(axis=2)
m = (sat > 25) & (a > 0.5)
print("shared: saturated pixels touching right edge:", int(m[:, 353].sum()),
      " bottom edge:", int(m[353, :].sum()),
      " left edge:", int(m[:, 0].sum()), " top edge:", int(m[0, :].sum()))
print("shared alpha at (353,353)=%d, (0,0)=%d, (353,0)=%d, (0,353)=%d" %
      (sh[353, 353, 3], sh[0, 0, 3], sh[0, 353, 3], sh[353, 0, 3]))
