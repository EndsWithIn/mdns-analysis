"""Match the unknown icon against App Store artwork, concurrently.

Interior-only comparison (a centred disc), so the corner mask is irrelevant.
"""

import concurrent.futures as cf
import io
import json
import os
import urllib.parse
import urllib.request

import numpy as np
from PIL import Image

UA = {"User-Agent": "icon-probe/1.0 (research)"}
SIG = b"\x89PNG\r\n\x1a\n"


def png_payload(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8] if j >= 0 and k > 0 else None


def get(url, timeout=12):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


unknown = Image.open(io.BytesIO(png_payload(open("icon-check/image-2", "rb").read()))).convert("RGBA")
T = 96
u = np.asarray(unknown.convert("RGB").resize((T, T), Image.LANCZOS)).astype(np.float32)
yy, xx = np.mgrid[0:T, 0:T]
inside = ((xx - (T - 1) / 2.0) ** 2 + (yy - (T - 1) / 2.0) ** 2) <= (T * 0.36) ** 2

TERMS = ["goggles", "ski goggles", "visor", "VR headset", "night vision", "snorkel",
         "motorcycle helmet", "binoculars", "snowboard", "scuba", "headset", "AR glasses",
         "smart glasses", "welding", "archery", "paintball", "airsoft", "sleep mask",
         "eye mask", "swim goggles", "Meta Quest", "Vision Pro", "steam VR",
         "polarized sunglasses", "lens", "optics", "tactical", "dive", "surf",
         "cycling", "golf", "range finder", "stargazing", "night sky", "Snow",
         "Goggle", "Ski", "Snowboard", "Dive", "Vision"]


def search(t):
    try:
        j = json.loads(get("https://itunes.apple.com/search?term=" + urllib.parse.quote(t)
                           + "&entity=software&limit=50&country=us"))
        return [(x.get("trackId"), x.get("trackName"),
                 x.get("artworkUrl512") or x.get("artworkUrl100")) for x in j.get("results", [])]
    except Exception:
        return []


cands = {}
with cf.ThreadPoolExecutor(max_workers=10) as ex:
    for res in ex.map(search, TERMS):
        for aid, name, art in res:
            if aid and art:
                cands.setdefault(aid, (name, art))
print("candidate apps: %d" % len(cands))

os.makedirs("artwork", exist_ok=True)


def fetch(item):
    aid, (name, art) = item
    p = "artwork/%d.jpg" % aid
    if not os.path.exists(p):
        big = art.replace("/512x512bb.", "/1024x1024bb.").replace("/100x100bb.", "/1024x1024bb.")
        try:
            open(p, "wb").write(get(big))
            im = Image.open(p)
            im.load()
        except Exception:
            try:
                os.remove(p)
            except Exception:
                pass
            return None
    try:
        im = Image.open(p)
        im.load()
        a = np.asarray(im.convert("RGB").resize((T, T), Image.LANCZOS)).astype(np.float32)
    except Exception:
        return None
    d = np.abs(a - u)[inside]
    return float(d.mean()), float(np.percentile(d, 90)), name, aid


rows = []
with cf.ThreadPoolExecutor(max_workers=12) as ex:
    for r in ex.map(fetch, list(cands.items())):
        if r:
            rows.append(r)

rows.sort(key=lambda z: z[0])
print("\nscored %d artworks" % len(rows))
print("%7s %7s  %-42s %s" % ("mean", "p90", "app", "trackId"))
for m, p90, name, aid in rows[:20]:
    print("%7.2f %7.2f  %-42s %s" % (m, p90, (name or "")[:42], aid))
print("\nworst in set: %.2f" % rows[-1][0])
