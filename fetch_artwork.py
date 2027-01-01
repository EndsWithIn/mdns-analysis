"""How far did the earlier download get? Then continue incrementally, serially,
in small batches so each run stays inside the time limit.
"""

import json
import os
import urllib.parse
import urllib.request

UA = {"User-Agent": "icon-probe/1.0 (research)"}
TERMS = ["goggles", "ski goggles", "visor", "VR headset", "night vision", "snorkel",
         "motorcycle helmet", "binoculars", "snowboard", "scuba", "headset", "AR glasses",
         "smart glasses", "welding", "archery", "paintball", "airsoft", "sleep mask",
         "eye mask", "swim goggles", "Meta Quest", "Vision Pro", "steam VR",
         "polarized sunglasses", "lens", "optics", "tactical", "dive", "surf",
         "cycling", "golf", "range finder", "stargazing", "night sky"]


def get(url, timeout=10):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
        return r.read()


have = set()
if os.path.isdir("artwork"):
    for f in os.listdir("artwork"):
        if f.endswith(".jpg"):
            have.add(f[:-4])
print("already downloaded: %d artworks" % len(have))

cands = {}
for t in TERMS:
    try:
        j = json.loads(get("https://itunes.apple.com/search?term=" + urllib.parse.quote(t)
                           + "&entity=software&limit=50&country=us"))
    except Exception as e:
        print("search failed %-14s %r" % (t, e))
        continue
    for x in j.get("results", []):
        aid, art = x.get("trackId"), x.get("artworkUrl512") or x.get("artworkUrl100")
        if aid and art:
            cands[str(aid)] = (x.get("trackName"), art)

json.dump(cands, open("candidates.json", "w"))
print("candidate apps found: %d (saved candidates.json)" % len(cands))
missing = [a for a in cands if a not in have]
print("still to fetch: %d" % len(missing))

os.makedirs("artwork", exist_ok=True)
done = 0
for aid in missing:
    name, art = cands[aid]
    big = art.replace("/512x512bb.", "/1024x1024bb.").replace("/100x100bb.", "/1024x1024bb.")
    try:
        blob = get(big, timeout=8)
        open("artwork/%s.jpg" % aid, "wb").write(blob)
        done += 1
    except Exception:
        pass
print("fetched this run: %d" % done)
print("total artworks now: %d" % len([f for f in os.listdir("artwork") if f.endswith(".jpg")]))
