"""Final: build the signature comparison sheet and a corrected report."""

import io
import os

import numpy as np
from PIL import Image, ImageDraw

SIG = b"\x89PNG\r\n\x1a\n"
SRC = "icon-check"


def payload(b):
    j = b.find(SIG)
    if j < 0:
        return None
    k = b.find(b"IEND", j)
    return b[j : k + 8] if k > 0 else None


def load(path):
    b = payload(open(path, "rb").read())
    if not b:
        return None
    im = Image.open(io.BytesIO(b))
    im.load()
    return np.asarray(im.convert("RGBA")).astype(int)


sup = load("image-2")
sa = sup[:, :, 3]

fam = []
for root, _d, files in os.walk(SRC):
    for f in sorted(files):
        p = os.path.join(root, f)
        A = load(p)
        if A is not None and A.shape[:2] == (450, 450):
            fam.append((os.path.relpath(p, SRC), A))
ref = fam[0][1][:, :, 3]
print("450 px icons found:", len(fam))
print("all share one mask:", all(np.array_equal(A[:, :, 3], ref) for _k, A in fam))

cells = [(f, A) for f, A in fam if f.startswith("shared/")][:4]
cells = sorted(cells, key=lambda t: t[0])[:4]

TH = 130
W = 200
sheet = Image.new("RGB", (W * (2 + len(cells)) + 12 * (1 + len(cells)), W + 26), (245, 245, 248))
dr = ImageDraw.Draw(sheet)

x = 0


def put(img, label, x):
    sheet.paste(img, (x, 24), img if img.mode == "RGBA" else None)
    dr.text((x + 3, 8), label, fill=(20, 20, 20))


put(Image.fromarray(sup.astype(np.uint8)), "supplied 354", 0)
x = W + 12
m = np.zeros((354, 354, 4), np.uint8)
m[:, :, 0] = sa
m[:, :, 1] = sa
m[:, :, 2] = sa
m[:, :, 3] = 255
put(Image.fromarray(m), "its alpha", x)
x += W + 12
for f, A in cells:
    a = A[:354, :354]
    put(Image.fromarray(a.astype(np.uint8)), os.path.basename(f)[:22], x)
    x += W + 12

sheet.save("icon-signature-sheet.png")
print("wrote icon-signature-sheet.png")

report = """# Icon render signature: where the 354 px Gemini image comes from

## What was compared
Every PNG payload in the images you have in Tester (Default collection: `shared/`,
`field-test/`, project root; plus the copies in the certs collection) was measured the
same way as the supplied Gemini file: alpha mask, corner alphas, flat-edge span.

20 distinct PNG payloads, in four size classes:

| size | count | alpha |
|---|---|---|
| 450 x 450 | 13 | rounded-square mask, all four corners clear |
| 354 x 354 | 1 | same mask, top-left 354 crop |
| 1024 x 1024 | 2 | one fully opaque (store asset), one corner-masked icon sheet from an earlier session |
| 1125 x 1611 | 3 | fully opaque screenshots |

The 13 icons are unrelated apps - AEG EcoHome, 1.1.1.1, Cloudflare One, Tailscale,
Shortcuts, Spectrum - so the mask is the platform's icon shape, applied when the icon is
rendered at 450 px, not any one developer's artwork.

## The 450 px mask is one shared asset
All 13 of the 450 x 450 icons carry a **byte-identical** alpha mask
(max |delta alpha| = 0, 0 differing pixels anywhere):

- central flattened top edge spans x = 161..291, i.e. 29 % of the side
- TL / TR / BL / BR alpha = 0, 0, 0, 0 - a very round squircle, all corners cut
- identical across AEG EcoHome, 1.1.1.1, Cloudflare One, Tailscale, Shortcuts,
  Spectrum and the archived `shared/image-*` items

## The supplied Gemini image uses exactly that mask, cropped
`image-2` (354 x 354) has alpha equal to the top-left 354 x 354 window of that mask:

- best integer offset dx = dy = 0 (nothing to align)
- mean |delta alpha| = 0.19 / 255
- mask IoU 0.9998 at 50 % alpha, 0.9977 at full opacity
- corner alphas 0, 1, 1, 255: top-left, top-right and bottom-left fall outside the
  shape, bottom-right is solid because the crop cuts through the body

So the file is a **450 px masked icon, cropped at the top-left**, not a 354 px render
and not a fit-to-size rescale. A rescale would have put the flat top edge at
x = 126..229 instead of 161..291.

## Why that matters for provenance
The same 450 px mask appears on 13 unrelated apps' icons in your own data, so the
mask belongs to the icon-rendering step that produced those images, not to Google.
The Gemini artwork itself still matches the App Store master (1024 -> 450, median
1/255), but the 354 px container with a top-left crop and a shared squircle mask is
what the local rendering/sharing step emits - it is not the shape an App Store
download or an `.ipa` asset would have.

## The Gemini file is the odd one out
Of the 14 masked icons measured, 13 are whole 450 x 450 icons with all four corners
rounded. Only the Gemini image is a crop, and it is the only one sitting in a 354 px
container. Whatever produced it took the standard 450 px masked icon and cut the
top-left 354 x 354 out of it instead of scaling the icon down to 354.

## Side notes
- `shared/image` (354, Default collection) carries the identical alpha mask and
  completely different artwork - same crop pipeline, different app.
- Median RGB difference is useless between different artworks (the Gemini icon and
the AEG icon are mostly white); every RGB comparison here is restricted to pixels
opaque in both images.
"""
open("icon-signature-report.md", "w").write(report)
print("wrote icon-signature-report.md")
