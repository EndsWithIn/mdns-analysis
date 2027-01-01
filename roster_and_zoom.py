"""Roster for the rebuilt sheet: the distinct 450 pictures, and a zoom search for how the
354 AEG mark relates to the 450 AEG icon.
"""

import glob
import hashlib
import io
import os

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"
NAMES = {
    "aeg-ecohome-app-icon": "AEG EcoHome",
    "cloudflare-one-agent": "Cloudflare One Agent",
    "tailscale": "Tailscale",
    "shortcuts": "Shortcuts",
    "oneoneone": "1.1.1.1",
}


def load(path):
    b = open(path, "rb").read()
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    im = Image.open(io.BytesIO(b[j:k + 8]))
    im.load()
    return im.convert("RGBA")


def label(path):
    n = os.path.basename(path).lower()
    for k, v in NAMES.items():
        if k in n:
            return v
    return os.path.basename(path)


roster = {}
for p in sorted(glob.glob("icon-check/**/*", recursive=True)):
    if not os.path.isfile(p):
        continue
    try:
        im = load(p)
    except Exception:
        continue
    if im.size[0] != im.size[1]:
        continue
    arr = np.asarray(im)
    if arr[:, :, 3].min() >= 250 and im.size[0] != 450:
        continue
    if im.size[0] != 450:
        continue
    rh = hashlib.sha1(arr[:, :, :3].tobytes()).hexdigest()[:10]
    roster.setdefault(rh, []).append((p, label(p)))

print("distinct 450 pictures: %d" % len(roster))
for i, (rh, items) in enumerate(sorted(roster.items(), key=lambda kv: kv[1][0][1]), 1):
    print("  %2d. %-22s %s   (%d file(s))"
          % (i, items[0][1], rh, len(items)))
    for p, _ in items:
        print("        %s" % p)

# zoom search: 354 AEG mark vs the 450 AEG icon artwork
t = load("icon-check/shared/image")
p450 = load("icon-check/root/aeg-ecohome-app-icon.png")
T = np.asarray(t).astype(np.int16)


def masked_crop(parent_rgba, zoom, side=354, S=450):
    w = int(round(S / zoom))
    src = parent_rgba.resize((w, w), Image.LANCZOS)
    # take the top-left S x S of the zoomed artwork, i.e. zoom about the top-left
    if w >= S:
        src = src.crop((0, 0, S, S))
    canvas = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    canvas.paste(src, (0, 0))
    c = S * 3
    big = canvas.resize((c, c), Image.LANCZOS)
    yy, xx = np.mgrid[0:c, 0:c]
    r = 127.0 * 3
    qx = np.clip(xx + 0.5, r, c - r)
    qy = np.clip(yy + 0.5, r, c - r)
    cov = np.clip(r - np.hypot(xx + 0.5 - qx, yy + 0.5 - qy) + 0.5, 0, 1)
    a = np.asarray(big).astype(np.float64)
    a[:, :, 3] *= cov
    out = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).resize((S, S), Image.LANCZOS)
    return out.crop((0, 0, side, side))


print("\nzoom search, 354 AEG mark vs the 450 AEG icon (lower is closer):")
best = None
for zoom in (0.5, 0.6, 0.7, 0.8, 0.9, 1.0, 1.1, 1.25, 1.4, 1.6, 1.8, 2.0):
    g = np.asarray(masked_crop(p450, zoom)).astype(np.int16)
    d = np.abs(T[:, :, :3] - g[:, :, :3]).max(axis=2)
    m = float(np.median(d))
    print("   zoom %.2f  median %3.0f  mean %5.1f" % (zoom, m, d.mean()))
    if best is None or m < best[1]:
        best = (zoom, m)
print("best: zoom %.2f, median %d" % best)

plain = np.asarray(p450.resize((354, 354), Image.LANCZOS)).astype(np.int16)
print("plain 450->354 resize of the AEG icon: median %d"
      % np.median(np.abs(T[:, :, :3] - plain[:, :, :3]).max(axis=2)))
