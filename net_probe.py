"""Can a project Python script reach the network? Needed to match the unknown icon
against App Store artwork via the iTunes Search API.
"""

import json
import urllib.error
import urllib.request

try:
    req = urllib.request.Request(
        "https://itunes.apple.com/search?term=goggles&entity=software&limit=3&country=us",
        headers={"User-Agent": "icon-probe/1.0"})
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read()
    print("HTTP ok, %d bytes" % len(body))
    j = json.loads(body)
    print("resultCount", j.get("resultCount"))
    for x in j.get("results", [])[:3]:
        print("   %-40s %s" % (x.get("trackName"), x.get("artworkUrl100")))
except Exception as e:
    print("network FAILED: %r" % (e,))
