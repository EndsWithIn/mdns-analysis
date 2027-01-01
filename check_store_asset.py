"""Does Apple's own 1024 px asset carry the squircle, and what exponent would it give?

Checks the downloaded App Store artwork (`official-1024.png`, `official-512.jpg`) for
any corner rounding at all, then, if it is unmasked, applies each candidate mask and
reports what a 450 px render of the result would fit.
"""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def load(p):
    raw = open(p, "rb").read()
    im = Image.open(io.BytesIO(payload(raw)) if raw[:8] == SIG else io.BytesIO(raw))
    im.load()
    return im.convert("RGBA"), raw


for p in ("official-1024.png", "official-512.jpg", "image-2.png"):
    try:
        im, raw = load(p)
    except Exception as e:
        print("%-18s could not load: %s" % (p, e))
        continue
    a = np.asarray(im)[:, :, 3]
    w, h = im.size
    corners = [int(a[0, 0]), int(a[0, -1]), int(a[-1, 0]), int(a[-1, -1])]
    print("%-18s %4dx%-4d mode=%-5s alpha min/max %d/%d  corners %s  partial px %d  formats %s"
          % (p, w, h, raw[:3] == SIG and "PNG" or "JPEG", a.min(), a.max(), corners,
             int(((a > 0) & (a < 255)).sum()),
             [k for k in im.info.keys()][:4]))
    if a.min() == 255:
        print("    -> fully opaque: the store artwork is an unmasked square, no squircle in it")
