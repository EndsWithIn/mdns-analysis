"""Find every PNG across all open repositories' zips and support bundles and hash
their alpha plane, so masks produced by one pipeline can be spotted.

Stage 1: inventory. Unzip any zip found, list every PNG, hash the alpha plane.
"""

import hashlib
import io
import os
import zipfile

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    if j < 0 or k < 0:
        return None
    return b[j : k + 8]


def alpha_hash(p):
    try:
        im = Image.open(io.BytesIO(payload(open(p, "rb").read())))
        im.load()
        A = np.asarray(im.convert("RGBA"))[:, :, 3]
    except Exception as e:
        return None, str(e)
    return hashlib.sha1(A.astype(np.uint8).tobytes()).hexdigest()[:10], A


zips = ["wifiman-support-file.zip"]
for z in zips:
    print("\n=== %s (%d bytes) ===" % (z, os.path.getsize(z)))
    with zipfile.ZipFile(z) as zf:
        names = zf.namelist()
        print("  %d entries" % len(names))
        pngs = [n for n in names if n.lower().endswith((".png", ".jpg", ".jpeg", ".heic"))]
        print("  image entries: %d" % len(pngs))
        exts = {}
        for n in names:
            e = os.path.splitext(n)[1].lower() or "(none)"
            exts[e] = exts.get(e, 0) + 1
        print("  by extension: %s" % ", ".join("%s %d" % (k, v) for k, v in sorted(exts.items(), key=lambda z: -z[1])))
        for n in pngs:
            print("    %s  %d bytes" % (n, zf.getinfo(n).file_size))
        # app icons are frequently stored without an extension or as .plist blobs
        cand = [n for n in names if "icon" in n.lower() or "logo" in n.lower()]
        if cand:
            print("  entries with icon/logo in the name: %s" % ", ".join(cand[:40]))
        out = "wifiman-" + os.path.basename(z) + ".list"
        with open(out, "w") as f:
            f.write("\n".join(names))
        print("  wrote %s" % out)
