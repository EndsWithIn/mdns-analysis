"""Is the 354 px crop bit-exact against the 450 px mask's top-left block?"""

import hashlib
import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def loadA(p):
    b = open(p, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    im = Image.open(io.BytesIO(b[j : k + 8]))
    im.load()
    return np.asarray(im.convert("RGBA"))[:, :, 3].astype(np.uint8)


big = loadA("icon-check/image-2")      # 450
small = loadA("image-2")               # 354
block = big[:354, :354]
print("450 px mask %s" % (big.shape,))
print("354 px crop %s" % (small.shape,))
print("difference against the top-left 354x354 block:")
d = block.astype(int) - small.astype(int)
print("  max |d| %d, RMS %.4f, differing pixels %d, identical %s"
      % (np.abs(d).max(), np.sqrt((d * d).mean()), int((d != 0).sum()),
         "yes" if not d.any() else "no"))
print("  sha1 450-block %s" % hashlib.sha1(block.tobytes()).hexdigest()[:16])
print("  sha1 crop      %s" % hashlib.sha1(small.tobytes()).hexdigest()[:16])

# symmetry of the 450 mask
print("\n450 mask symmetry: max |d| vs its own 180 deg rotation %d, vs mirror-x %d"
      % (np.abs(big.astype(int) - big[::-1, ::-1].astype(int)).max(),
         np.abs(big.astype(int) - big[:, ::-1].astype(int)).max()))
