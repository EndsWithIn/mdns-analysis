"""Probe: what does the icon-check walk find now, and do the 450 files still share one
alpha plane? Establishes the counts the rebuilt sheet must state.
"""

import glob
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


print("field-test contents:")
for p in sorted(glob.glob("icon-check/field-test/**", recursive=True)):
    if os.path.isfile(p):
        print("   %-52s %d bytes" % (p, os.path.getsize(p)))

rows = []
for root, dirs, fs in os.walk("icon-check"):
    for f in sorted(fs):
        p = os.path.join(root, f)
        try:
            pl = payload(open(p, "rb").read())
            if not pl:
                continue
            im = Image.open(io.BytesIO(pl))
            im.load()
        except Exception:
            continue
        if im.size[0] != im.size[1]:
            continue
        rgba = np.asarray(im.convert("RGBA"))
        transp = rgba[:, :, 3].min() < 250
        rows.append(dict(path=p, W=im.size[0], transp=transp,
                         ah=hashlib.sha1(rgba[:, :, 3].tobytes()).hexdigest()[:10],
                         rh=hashlib.sha1(rgba[:, :, :3].tobytes()).hexdigest()[:10]))

print("\nall square PNGs found (%d):" % len(rows))
for r in sorted(rows, key=lambda z: (z["W"], z["ah"], z["path"])):
    print("   %-48s W %-5d alpha %s%s"
          % (r["path"], r["W"], r["ah"], "" if r["transp"] else "  (fully opaque)"))

for group in (450, 354, 1024):
    g = [r for r in rows if r["W"] == group]
    print("\nW=%d: %d files, %d distinct pictures, %d distinct alphas"
          % (group, len(g), len({r["rh"] for r in g}), len({r["ah"] for r in g})))
    for ah, n in sorted({r["ah"]: sum(1 for x in g if x["ah"] == r["ah"]) for r in g}.items()):
        print("    alpha %s used by %d file(s)" % (ah, n))
