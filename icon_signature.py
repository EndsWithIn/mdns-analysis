"""Run the Gemini render-signature test on other icon-sized images.

Signature established for the supplied Gemini image:
  * alpha mask of a rounded square, corner radius r = 127 px
  * opaque row0 span and col0 span both imply source side S = 450 px
  * the file is only 354 px wide/tall -> the top-left 354x354 crop
    (TL/TR/BL corners transparent, BR corner opaque, tips sliced)
"""

import io
import os

import numpy as np
from PIL import Image

SRC = "icon-check"
MD = "icon-signature-report.md"
PNG_SIG = b"\x89PNG\r\n\x1a\n"


def pngs_in(b):
    out, i = [], 0
    while True:
        j = b.find(PNG_SIG, i)
        if j < 0:
            break
        k = b.find(b"IEND", j)
        if k < 0:
            break
        out.append(b[j : k + 8])
        i = k + 8
    return out


def kind_of(b):
    if b[:8] == PNG_SIG:
        return "PNG"
    if b[:8] == b"bplist00":
        return "bplist"
    if b[:2] == b"\xff\xd8":
        return "JPEG"
    if b[:6] in (b"GIF87a", b"GIF89a"):
        return "GIF"
    return "other"


def span(mask):
    idx = np.nonzero(mask)[0]
    if not len(idx):
        return None
    return int(idx[0]), int(idx[-1])


def measure(im):
    a = np.asarray(im.convert("RGBA"))[:, :, 3].astype(int)
    H, W = a.shape
    d = {
        "size": (W, H),
        "corners": [int(a[0, 0]), int(a[0, -1]), int(a[-1, 0]), int(a[-1, -1])],
        "amin": int(a.min()),
    }
    solid = a > 250
    st, sl = span(solid[0]), span(solid[:, 0])
    if a.min() == 255:
        d["verdict"] = "opaque - no alpha mask, cannot be a masked render"
        return d
    if not (st and sl):
        d["verdict"] = "alpha present but no solid run on row0/col0"
        return d
    r = (st[0] + sl[0]) / 2.0
    S = ((st[1] + 1 + st[0]) + (sl[1] + 1 + sl[0])) / 2.0
    d.update(
        r=r,
        S=S,
        ratio=r / S if S else 0.0,
        cutright=W - 1 - st[1],
        cutbottom=H - 1 - sl[1],
    )
    if abs(W - 354) <= 1 and abs(r - 127) <= 2 and abs(S - 450) <= 3:
        d["verdict"] = "MATCH: 450 px render, top-left 354 crop"
    elif S <= W + 2 and min(d["corners"][:3]) < 10:
        d["verdict"] = "full icon, all four corners rounded, no crop"
    elif d["corners"][3] > 240 and d["corners"][0] < 10:
        d["verdict"] = "cropped from a larger render"
    else:
        d["verdict"] = "rounded mask, geometry does not fit a corner crop"
    return d


rows = []
paths = []
for root, _dirs, files in os.walk(SRC):
    for f in sorted(files):
        paths.append(os.path.join(root, f))
for path in sorted(paths):
    name = os.path.relpath(path, SRC)
    b = open(path, "rb").read()
    kind = kind_of(b)
    blobs = pngs_in(b)
    if not blobs:
        rows.append((name, kind, "-", "-", "-", "-", "no PNG payload (%s)" % kind))
        continue
    best = None
    for blob in blobs:
        try:
            im = Image.open(io.BytesIO(blob))
            im.load()
        except Exception as exc:  # pragma: no cover
            continue
        d = measure(im)
        if best is None or d["size"][0] * d["size"][1] > best["size"][0] * best["size"][1]:
            best = d
    if best is None:
        rows.append((name, kind, "-", "-", "-", "-", "PNG payload not decodable"))
        continue
    W, H = best["size"]
    c = best["corners"]
    rows.append(
        (
            name,
            kind + (" /%d PNG" % len(blobs) if len(blobs) > 1 else ""),
            "%dx%d" % (W, H),
            "%d,%d,%d,%d" % tuple(c),
            ("%.0f" % best["r"]) if "r" in best else "-",
            ("%.0f" % best["S"]) if "S" in best else "-",
            best["verdict"],
        )
    )

hdr = ("image", "container", "size", "corner alpha TL,TR,BL,BR", "r", "S", "verdict")
w = [max(len(str(r[i])) for r in rows + [hdr]) for i in range(len(hdr))]
lines = []
for r in [hdr] + rows:
    lines.append("  ".join(str(v).ljust(w[i]) for i, v in enumerate(r)).rstrip())
text = "\n".join(lines)
print(text)

hits = [r[0] for r in rows if r[6].startswith("MATCH")]
print()
print("same signature as the Gemini image:", ", ".join(hits) if hits else "none")

with open(MD, "w") as f:
    f.write("# Icon render-signature check\n\n")
    f.write(
        "Reference signature (Gemini image-2): rounded-square alpha mask, corner radius "
        "r = 127 px, source side S = 450 px, file kept as the top-left 354x354 crop.\n\n"
    )
    f.write("```\n" + text + "\n```\n\n")
    f.write(
        "corner alpha = alpha at top-left, top-right, bottom-left, bottom-right.\n"
        "A full App Store style icon has all four corners rounded (transparent) and S equal to "
        "its own side; a corner crop has transparent TL/TR/BL and an opaque BR.\n"
    )
