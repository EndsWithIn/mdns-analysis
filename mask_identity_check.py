"""Are the 13 files at 450 px the same icon, or different icons sharing one mask?
And how does the 1024 radius compare with Apple's own icon grid?
"""

import hashlib
import io
import os

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8] if j >= 0 and k > 0 else None


print("%-52s %5s %10s %10s %9s" % ("file", "px", "alpha hash", "rgb hash", "bytes"))
seen_a, seen_r = {}, {}
for root, dirs, files in os.walk("icon-check"):
    for f in sorted(files):
        p = os.path.join(root, f)
        blob = open(p, "rb").read()
        pl = payload(blob)
        if not pl:
            continue
        try:
            im = Image.open(io.BytesIO(pl))
            im.load()
        except Exception:
            continue
        if im.size[0] != im.size[1]:
            continue
        rgba = np.asarray(im.convert("RGBA"))
        A = rgba[:, :, 3]
        if A.min() >= 250:
            continue
        ah = hashlib.sha1(A.tobytes()).hexdigest()[:10]
        rh = hashlib.sha1(rgba[:, :, :3].tobytes()).hexdigest()[:10]
        seen_a.setdefault(ah, []).append(p)
        seen_r.setdefault(rh, []).append(p)
        print("%-52s %5d %10s %10s %9d" % (p[:52], im.size[0], ah, rh, len(pl)))

print("\n=== distinct masks (alpha) ===")
for h, ps in sorted(seen_a.items(), key=lambda z: -len(z[1])):
    print("   %s : %d file(s)" % (h, len(ps)))
    for p in ps:
        print("       %s" % p)

print("\n=== distinct pictures (RGB) ===")
for h, ps in sorted(seen_r.items(), key=lambda z: -len(z[1])):
    print("   %s : %d file(s)  e.g. %s" % (h, len(ps), ps[0]))

print("\n=== Apple's icon grid, for comparison ===")
for frac, label in ((0.2237, "iOS/macOS app-icon grid corner (22.37 %)"),
                    (0.2246, "measured 1024 file (229.38 / 1024)")):
    print("   %-42s at 450 px -> %6.2f px ; at 354 px -> %6.2f px" % (label, 450 * frac, 354 * frac))
print("\n   450 cluster and 354 file both sit near 117-119 px:")
print("     26.00 %% of 450  = %.2f px" % (0.26 * 450))
print("     33.60 %% of 354  = %.2f px" % (0.336 * 354))
print("   Apple's grid would give 100.7 px at 450 and 79.2 px at 354.")
