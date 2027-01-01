"""What is icon-check/shared/image, the other 354x354 bplist UIImage?

Two 354 bplists exist and their payloads differ. Decide whether that is
  (a) the same picture encoded twice  -> a re-encode in the chain, or
  (b) a different picture             -> an eighth app at 354.
Then render it beside the Gemini 354 so it can be read by eye.
"""

import io

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"


def payload(path):
    b = open(path, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8]


def load(path):
    im = Image.open(io.BytesIO(payload(path)))
    im.load()
    return im.convert("RGBA")


a = load("image-2")                  # Gemini 354
b = load("icon-check/shared/image")  # the other one

print("root image-2          %dx%d  %s" % (a.size[0], a.size[1], a.mode))
print("shared/image          %dx%d  %s" % (b.size[0], b.size[1], b.mode))

pa, pb = np.asarray(a), np.asarray(b)
print("\npixel comparison:")
if pa.shape == pb.shape:
    d = np.abs(pa.astype(np.int16) - pb.astype(np.int16))
    print("  identical pixels: %s" % np.array_equal(pa, pb))
    print("  mean abs difference: %.2f/255" % d[:, :, :3].mean())
    print("  alpha planes identical: %s" % np.array_equal(pa[:, :, 3], pb[:, :, 3]))
    print("  pixels differing by more than 8: %.1f%%"
          % (100.0 * (d[:, :, :3].max(axis=2) > 8).mean()))

# what does each look like
for tag, im in (("shared-image-354", b),):
    canvas = Image.new("RGB", (im.size[0], im.size[1]), (255, 255, 255))
    canvas.paste(im, (0, 0), im)
    canvas = canvas.resize((im.size[0] * 2, im.size[1] * 2), Image.LANCZOS)
    canvas.save(tag + ".png")
    print("saved %s.png (%dx%d)" % (tag, canvas.size[0], canvas.size[1]))

# side by side, big
S = 354
pair = Image.new("RGB", (S * 2 + 120, S + 60), (255, 255, 255))
for i, im in enumerate((a, b)):
    flat = Image.new("RGB", (S, S), (255, 255, 255))
    flat.paste(im, (0, 0), im)
    pair.paste(flat, (40 + i * (S + 40), 40))
pair.save("two-354s.png")
print("saved two-354s.png")

# dominant colours of the unknown one, to guess the brand
op = pb[:, :, 3] > 200
px = pb[op][:, :3].astype(np.int32)
q = (px // 16) * 16
keys, counts = np.unique(q, axis=0, return_counts=True)
order = np.argsort(-counts)
print("\nshared/image dominant colours:")
for i in order[:6]:
    r, g, bb = keys[i]
    print("   #%02X%02X%02X  %5.1f%%" % (r, g, bb, 100.0 * counts[i] / counts.sum()))
