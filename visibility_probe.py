"""Probe: which project paths can a run actually see right now?

The run sandbox has a 500-file budget, and a scratch cache of 1,185 store thumbnails was
written into this project. This lists the directories that matter.
"""

import os

for d in (".", "icon-check", "icon-check/shared", "icon-check/root", "icon-check/screens",
          "thumbs", "artwork", "sq"):
    try:
        names = sorted(os.listdir(d))
    except FileNotFoundError:
        print("%-22s MISSING" % d)
        continue
    except Exception as e:
        print("%-22s error %r" % (d, e))
        continue
    print("%-22s %4d entries: %s" % (d, len(names), ", ".join(names[:12])
                                     + (" ..." if len(names) > 12 else "")))
