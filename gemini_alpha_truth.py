"""Ground truth on the supplied Gemini image (project root 'image-2') and on
the 450 x 450 icon family whose alpha mask is byte-identical."""

import io
import os

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def png_from(path):
    b = open(path, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j : k + 8]


def load(path):
    im = Image.open(io.BytesIO(png_from(path)))
    im.load()
    return np.asarray(im.convert("RGBA")).astype(int)


def spans(v, th=250):
    idx = np.nonzero(v > th)[0]
    return (int(idx[0]), int(idx[-1])) if len(idx) else None


A = load("image-2")            # the supplied file, project root
print("supplied image-2 alpha:", A.shape)
a = A[:, :, 3]
H, W = a.shape

print("\ncorner 5x5 alpha blocks")
for nm, sl in [
    ("TL", (slice(0, 5), slice(0, 5))),
    ("TR", (slice(0, 5), slice(W - 5, W))),
    ("BL", (slice(H - 5, H), slice(0, 5))),
    ("BR", (slice(H - 5, H), slice(W - 5, W))),
]:
    print(" ", nm)
    for row in a[sl]:
        print("   ", " ".join("%3d" % v for v in row))

print("\nrow 0 solid span:", spans(a[0]), "  col 0 solid span:", spans(a[:, 0]))
print("row H-1 solid span:", spans(a[H - 1]), "  col W-1 solid span:", spans(a[:, W - 1]))
for e, name in [(a[:, -1], "right edge"), (a[-1, :], "bottom edge"), (a[0, :], "top"), (a[:, 0], "left")]:
    print("%-12s mean alpha %6.1f  min %3d  max %3d  fully opaque %d/%d"
          % (name, e.mean(), e.min(), e.max(), int((e > 250).sum()), len(e)))

print("\nalpha map, every 16 px ('#'=255, '+'=partial, '.'=0)")
step = 16
for y in range(0, H, step):
    line = ""
    for x in range(0, W, step):
        v = a[y, x]
        line += "#" if v > 250 else ("+" if v > 0 else ".")
    print(" %3d %s" % (y, line))

print("\nbottom-right region, alpha at 8 px steps (rows 296..353)")
print("      " + "".join("%4d" % x for x in range(296, W, 8)))
for y in range(296, H, 8):
    print(" %3d  " % y + "".join("%4d" % a[y, x] for x in range(296, W, 8)))

# --- family mask -----------------------------------------------------------
fam_path = "icon-check/image-2"   # a 450 family member (bplist)
F = load(fam_path)[:, :, 3]
print("\nfamily member %s : %s row0 span %s" % (fam_path, F.shape, spans(F[0])))

# TL corner comparison
def tl_patch(M, n=140):
    return M[:n, :n]

same = tl_patch(F, 128) - tl_patch(a, 128)
print("\nTL 128x128 patch: supplied - family(450, no scaling): max %d mean %.2f"
      % (np.abs(same).max(), np.abs(same).mean()))

Fi = np.asarray(Image.fromarray(F.astype(np.uint8)).resize((354, 354), Image.LANCZOS)).astype(int)
d = Fi[:128, :128] - a[:128, :128]
print("TL 128x128 patch: supplied - family scaled to 354:   max %d mean %.2f  (px>8: %d)"
      % (np.abs(d).max(), np.abs(d).mean(), int((np.abs(d) > 8).sum())))

Fc = F[:354, :354]
d2 = Fc[:128, :128] - a[:128, :128]
print("TL 128x128 patch: supplied - family cropped TL 354:  max %d mean %.2f  (px>8: %d)"
      % (np.abs(d2).max(), np.abs(d2).mean(), int((np.abs(d2) > 8).sum())))

print("\ntop-edge solid start per row, supplied vs family-scaled-354 vs family-450")
for y in (0, 2, 4, 8, 16, 32, 64, 96, 126):
    s1 = spans(a[y])
    s2 = spans(Fi[y])
    s3 = spans(F[y])
    print("  row %3d  supplied %-12s fam@354 %-12s fam@450 %-12s" % (y, s1, s2, s3))

print("\nleft-edge solid start per col (supplied):")
for x in (0, 2, 4, 8, 16, 32, 64, 96, 126):
    print("  col %3d  %s" % (x, spans(a[:, x])))
