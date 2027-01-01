import numpy as np
from PIL import Image

a = np.asarray(Image.open("image-2.png").convert("RGBA"))
al = a[..., 3]
print("alpha percentiles:", [int(np.percentile(al, p)) for p in (0, 1, 5, 50, 95, 99, 100)])
print("fraction fully opaque %.3f, fully transparent %.3f" % ((al == 255).mean(), (al == 0).mean()))

def corner(name, sl_y, sl_x, n=12):
    print("--", name)
    for y in sl_y:
        print("   y=%3d " % y + " ".join("%3d" % al[y, x] for x in sl_x))

corner("top-left", range(0, 8), range(0, 14))
corner("top-right", range(0, 8), range(340, 354))
corner("bottom-left", range(346, 354), range(0, 14))
corner("bottom-right", range(346, 354), range(340, 354))

# silhouette: last column/row where alpha > 8
for label, vec in (("column max alpha", al.max(axis=0)), ("row max alpha", al.max(axis=1))):
    hits = np.nonzero(vec > 8)[0]
    print(label, "first", hits[0], "last", hits[-1], "n", len(hits))

print("alpha at row 0:", [(x, int(al[0, x])) for x in range(0, 354, 25)])
print("alpha at row 353:", [(x, int(al[353, x])) for x in range(0, 354, 25)])
print("alpha at col 0:", [(y, int(al[y, 0])) for y in range(0, 354, 25)])
print("alpha at col 353:", [(y, int(al[y, 353])) for y in range(0, 354, 25)])

rgb = a[..., :3].astype(int)
print("row 1 sample:", [tuple(rgb[1, x]) for x in (0, 20, 60, 120, 200, 300, 353)])
print("col 1 sample:", [tuple(rgb[y, 1]) for y in (0, 20, 60, 120, 200, 300, 353)])
