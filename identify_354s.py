"""Settle the identity of the two 354 files before the sheet labels them.

  root image-2          - the Gemini file, established earlier as a top-left 354 crop of
                          a 450 render whose corner is a CIRCULAR r=127 mask.
  shared/image          - 354, dark with red. Is it a crop of the 450 AEG icon by the same
                          tool, or an independent render?

Test: take the matching 450 parent, render it at 450, apply r=127 circular mask, crop
top-left 354, and compare against the 354 file.
"""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def load(path):
    b = open(path, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    im = Image.open(io.BytesIO(b[j:k + 8]))
    im.load()
    return im.convert("RGBA")


def crop_render(parent, side):
    """Resize the 1024/450 parent to 450, round-mask r=127, take the top-left `side`."""
    src = parent.convert("RGBA")
    big = src.resize((450, 450), Image.LANCZOS)
    S = 450
    c = S * 4
    big = big.resize((c, c), Image.LANCZOS)
    yy, xx = np.mgrid[0:c, 0:c]
    r = 127.0 * 4
    px, py = xx + 0.5 - 0.5, yy + 0.5 - 0.5
    qx = np.clip(px, r, c - r)
    qy = np.clip(py, r, c - r)
    dist = np.hypot(px - qx, py - qy)
    cov = np.clip(r - dist + 0.5, 0, 1)
    arr = np.asarray(big).astype(np.float64)
    arr[:, :, 3] = arr[:, :, 3] * cov
    out = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8)).resize((S, S), Image.LANCZOS)
    return out.crop((0, 0, side, side))


def alpha_edges(rgba):
    a = np.asarray(rgba)[:, :, 3]
    op = a > 128
    row0 = np.where(op[0])[0]
    col0 = np.where(op[:, 0])[0]
    return dict(row0=(row0.min(), row0.max()) if len(row0) else None,
                col0=(col0.min(), col0.max()) if len(col0) else None,
                corners=(int(a[0, 0]), int(a[0, -1]), int(a[-1, 0]), int(a[-1, -1])))


CASES = [
    ("root image-2 (Gemini 354)", "image-2", "official-1024.png"),
    ("shared/image (354)", "icon-check/shared/image",
     "icon-check/root/aeg-ecohome-app-icon.png"),
]

for label, path, parent in CASES:
    t = load(path)
    print("\n=== %s ===" % label)
    print("  size %s" % (t.size,))
    print("  alpha edges: %s" % alpha_edges(t))
    try:
        p = load(parent)
    except FileNotFoundError:
        print("  parent %s missing" % parent)
        continue
    print("  parent %s %s" % (parent, p.size))
    guess = crop_render(p, 354)
    ta, ga = np.asarray(t), np.asarray(guess)
    d = np.abs(ta.astype(np.int16) - ga.astype(np.int16))
    rgb = d[:, :, :3].max(axis=2)
    print("  vs crop-of-parent: median %d/255, mean %.2f, within 4: %.1f%%, within 12: %.1f%%"
          % (np.median(rgb), d[:, :, :3].mean(), 100 * (rgb <= 4).mean(), 100 * (rgb <= 12).mean()))
    al = np.abs(ta[:, :, 3].astype(np.int16) - ga[:, :, 3].astype(np.int16))
    print("  alpha: median diff %d, max %d, within 8: %.1f%%"
          % (np.median(al), al.max(), 100 * (al <= 8).mean()))
    # plain proportional resize, as an alternative hypothesis
    flat = crop_render(p, 354)
    plain = p.resize((354, 354), Image.LANCZOS)
    dp = np.abs(np.asarray(t)[:, :, :3].astype(np.int16)
                - np.asarray(plain)[:, :, :3].astype(np.int16)).max(axis=2)
    print("  vs plain 450->354 resize of parent: median %d" % np.median(dp))
