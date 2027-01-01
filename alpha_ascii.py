import numpy as np
from PIL import Image

a = np.asarray(Image.open("image-2.png").convert("RGBA"))
al = a[..., 3]
H, W = al.shape

# coarse ascii map: 40x40 cells
step = 9
print("alpha map (each cell = %d px, chars: ' '=0  .=<64  o=<160  O=<250  #=255)" % step)
for y in range(0, H, step):
    row = ""
    for x in range(0, W, step):
        v = al[y:y+step, x:x+step].mean()
        row += " " if v < 8 else "." if v < 64 else "o" if v < 160 else "O" if v < 250 else "#"
    print("%3d %s" % (y, row))

# composite over magenta so the mask is obvious
mg = np.zeros((H, W, 4), np.uint8)
mg[..., 0] = 255
mg[..., 2] = 255
mg[..., 3] = 255
alpha = (al / 255.0)[..., None]
out = a[..., :3] * alpha + mg[..., :3] * (1 - alpha)
Image.fromarray(out.astype(np.uint8)).save("shared-on-magenta.png")
print("saved shared-on-magenta.png")
