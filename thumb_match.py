"""Fetch small (100 px) store thumbnails and score them against the unknown icon.

100 px is enough to test a silhouette: the unknown picture is a black squircle with a
grey goggle shape. Scoring is interior-only at 96 px, so the corner mask is irrelevant.
"""

import io
import json
import os
import time
import urllib.parse
import urllib.request

import numpy as np
from PIL import Image

UA = {"User-Agent": "icon-probe/1.0 (research)"}
SIG = b"\x89PNG\r\n\x1a\n"
THUMBS = "thumbs"
CAP = 1400         # downloads per run; the time guard below is the real limit


def png_payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8] if j >= 0 and k > 0 else None


def get(url, timeout=8):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


# ---- candidates: reuse cache if present -------------------------------------
if os.path.exists("candidates.json"):
    cands = json.load(open("candidates.json"))
    print("candidates.json loaded: %d apps" % len(cands))
else:
    print("building candidates.json ...")
    TERMS = ["goggles", "ski goggles", "visor", "VR headset", "night vision", "snorkel",
             "motorcycle helmet", "binoculars", "snowboard", "scuba", "headset", "AR glasses",
             "smart glasses", "welding", "archery", "paintball", "airsoft", "sleep mask",
             "eye mask", "swim goggles", "Meta Quest", "Vision Pro", "steam VR",
             "sunglasses", "lens", "optics", "tactical", "dive", "surf",
             "cycling", "golf", "range finder", "stargazing", "night sky"]
    cands = {}
    for t in TERMS:
        try:
            j = json.loads(get("https://itunes.apple.com/search?term=" + urllib.parse.quote(t)
                               + "&entity=software&limit=50&country=us"))
        except Exception:
            continue
        for x in j.get("results", []):
            aid, art = x.get("trackId"), x.get("artworkUrl100")
            if aid and art:
                cands[str(aid)] = [x.get("trackName"), art]
    json.dump(cands, open("candidates.json", "w"))
    print("candidates.json written: %d apps" % len(cands))

os.makedirs(THUMBS, exist_ok=True)
have = {f[:-4] for f in os.listdir(THUMBS) if f.endswith(".jpg")}
missing = [a for a in cands if a not in have]
print("have %d thumbs, %d to go" % (len(have), len(missing)))

t0 = time.time()
fetched = 0
for aid in missing:
    if fetched >= CAP or time.time() - t0 > 150:
        break
    try:
        blob = get(cands[aid][1])
        open(os.path.join(THUMBS, aid + ".jpg"), "wb").write(blob)
        fetched += 1
    except Exception:
        open(os.path.join(THUMBS, aid + ".jpg"), "wb").write(b"")   # mark as tried
print("fetched %d this run in %.1fs" % (fetched, time.time() - t0))

# ---- score whatever is available -------------------------------------------
unknown = Image.open(io.BytesIO(png_payload(open("icon-check/image-2", "rb").read()))).convert("RGB")
T = 96
u = np.asarray(unknown.resize((T, T), Image.LANCZOS)).astype(np.float32)
yy, xx = np.mgrid[0:T, 0:T]
inside = ((xx - (T - 1) / 2.0) ** 2 + (yy - (T - 1) / 2.0) ** 2) <= (T * 0.36) ** 2

rows = []
for f in os.listdir(THUMBS):
    if not f.endswith(".jpg"):
        continue
    adj = (0.299 * u[:, :, 0] + 0.587 * u[:, :, 1] + 0.114 * u[:, :, 2])
    try:
        im = Image.open(os.path.join(THUMBS, f))
        im.load()
        if im.size[0] < 50:
            continue
        a = np.asarray(im.convert("RGB").resize((T, T), Image.LANCZOS)).astype(np.float32)
    except Exception:
        continue
    d = np.abs(a - u)[inside]
    rows.append((float(d.mean()), float(np.percentile(d, 90)), cands[f[:-4]][0], f[:-4]))

rows.sort(key=lambda z: z[0])
print("\nscored %d thumbnails" % len(rows))
print("%7s %7s  %-44s %s" % ("mean", "p90", "app", "trackId"))
for m, p90, name, aid in rows[:20]:
    print("%7.2f %7.2f  %-44s %s" % (m, p90, (name or "")[:44], aid))
if rows:
    print("\nworst in set: %.2f" % rows[-1][0])
    print("median mean-diff: %.2f" % float(np.median([r[0] for r in rows])))
