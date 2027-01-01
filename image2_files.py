"""Pin down the two image-2 files and their edge statistics."""

import io
import hashlib

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def payload(p):
    b = open(p, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def loadA(p):
    im = Image.open(io.BytesIO(payload(p)))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.float64)


for p in ("image-2", "icon-check/image-2", "icon-check/shared/image",
          "icon-check/shared/image-2", "image-2.png"):
    try:
        A = loadA(p)
    except Exception as e:
        print("%-28s %s" % (p, e))
        continue
    h, w = A.shape
    print("\n%s  %dx%d" % (p, w, h))
    print("  alpha min %d max %d, area %.4f of canvas, partial px %d, levels %d"
          % (A.min(), A.max(), A.sum() / 255 / (w * h), int(((A > 0) & (A < 255)).sum()), len(np.unique(A))))
    print("  corners TL %d TR %d BL %d BR %d" % (A[0, 0], A[0, -1], A[-1, 0], A[-1, -1]))
    print("  edge mean alpha  L %.1f  R %.1f  T %.1f  B %.1f"
          % (A[:, 0].mean(), A[:, -1].mean(), A[0, :].mean(), A[-1, :].mean()))
    print("  sha1 of alpha plane %s" % hashlib.sha1(A.astype(np.uint8).tobytes()).hexdigest()[:16])
    # where does the fully transparent band on the right start?
    colmax = A.max(axis=0)
    last = np.nonzero(colmax > 0)[0]
    rowmax = A.max(axis=1)
    lastr = np.nonzero(rowmax > 0)[0]
    print("  opaque extent: columns %d..%d, rows %d..%d" % (last[0], last[-1], lastr[0], lastr[-1]))
    if w > 360:
        print("  content of the top-left 354x354 block: alpha max %d, area %.4f"
              % (A[:354, :354].max(), A[:354, :354].sum() / 255 / 354 / 354))
