"""Identify what produced the 985-byte wrapper around each PNG.

Dump the NSKeyedArchiver object graph properly (plistlib), then compare the wrapper
regions across all nine files byte for byte. If the non-payload objects are identical,
one encoder wrote all of them and its signature can be named.
"""

import glob
import hashlib
import os
import plistlib

SIG = b"\x89PNG\r\n\x1a\n"

TARGETS = [
    "image-2",
    "icon-check/shared/image",
    "icon-check/image-2",
    "icon-check/shared/image-2",
    "icon-check/shared/image-4",
    "icon-check/shared/image-5",
    "icon-check/field-test/image",
    "icon-check/field-test/image-3",
]


def parts(path):
    raw = open(path, "rb").read()
    j = raw.find(SIG)
    k = raw.find(b"IEND", j)
    end = k + 8 if k > 0 else len(raw)
    return raw[:j], raw[j:end], raw[end:]


# ------------------------------------------------------------ full graph dump ----
p0 = "image-2"
head, png, tail = parts(p0)
print("=== the wrapper around %s ===" % p0)
print("  prefix %d bytes, payload %d bytes, suffix %d bytes" % (len(head), len(png), len(tail)))

d = plistlib.loads(open(p0, "rb").read())
print("\n  top-level keys: %s" % sorted(d.keys()))
print("  $archiver: %r" % d.get("$archiver"))
print("  $version:  %r" % d.get("$version"))
objs = d.get("$objects", [])
print("  $objects:  %d" % len(objs))
print("  $top:      %r" % (d.get("$top"),))

print("\n  every object:")
for i, o in enumerate(objs):
    if isinstance(o, bytes):
        show = "<%d bytes of binary data>" % len(o)
    elif isinstance(o, plistlib.UID):
        show = "UID(%d)" % o.data
    elif isinstance(o, dict):
        show = "dict(%s)" % ", ".join(str(k) for k in o.keys())
    else:
        show = repr(o)[:160]
    print("    [%2d] %s" % (i, show))

# the class names UIKit recorded
print("\n  classes:")
for i, o in enumerate(objs):
    if isinstance(o, dict) and "$classname" in o:
        print("    [%2d] %s  (super: %s)" % (i, o["$classname"],
              "UID(%d)" % o["$class"].data if isinstance(o.get("$class"), plistlib.UID) else "-"))

# the UIImage's own key/value pairs
for i, o in enumerate(objs):
    if isinstance(o, dict) and o.get("$classname") == "UIImage":
        print("\n  UIImage object [%d] keys:" % i)
        for k, v in o.items():
            if isinstance(v, plistlib.UID):
                tgt = objs[v.data]
                if isinstance(tgt, bytes):
                    v = "<%d bytes>" % len(tgt)
                elif isinstance(tgt, dict):
                    v = "UID(%d) -> dict(%s)" % (v.data, ", ".join(map(str, tgt.keys())))
                else:
                    v = "UID(%d) -> %r" % (v.data, tgt)
            print("      %-24s %s" % (k, v))
        props = o.get("UIImageProperties")
        if isinstance(props, plistlib.UID):
            pd = objs[props.data]
            if isinstance(pd, dict):
                keys = pd.get("NS.keys", [])
                vals = pd.get("NS.objects", [])
                print("\n  UIImageProperties, resolved:")
                for kk, vv in zip(keys, vals):
                    key = objs[kk.data] if isinstance(kk, plistlib.UID) else kk
                    val = objs[vv.data] if isinstance(vv, plistlib.UID) else vv
                    print("      %-26s %r" % (key, val))

# ---------------------------------------------------- wrapper equality check ----
print("\n=== wrapper regions across all files ===")
print("  %-40s %6s %8s %8s  %s" % ("file", "prefix", "payload", "suffix", "prefix sha1"))
pref, suff = {}, {}
for p in TARGETS:
    if not os.path.exists(p):
        print("  %-40s MISSING" % p)
        continue
    h, pl, t = parts(p)
    ph = hashlib.sha1(h).hexdigest()[:12]
    th = hashlib.sha1(t).hexdigest()[:12]
    pref.setdefault(ph, []).append(p)
    suff.setdefault((th, len(t)), []).append(p)
    print("  %-40s %6d %8d %8d  %s" % (p, len(h), len(pl), len(t), ph))

print("\n  distinct wrapper prefixes: %d" % len(pref))
for h, ps in pref.items():
    print("    %s  %d file(s)" % (h, len(ps)))
    for p in ps:
        print("        %s" % p)

print("\n  distinct wrapper suffixes: %d" % len(suff))
for (h, n), ps in suff.items():
    print("    %s (%d bytes)  %d file(s)" % (h, n, len(ps)))

# where do prefix/suffix actually differ
if len(pref) > 1:
    ref = parts(TARGETS[0])
    for p in TARGETS[1:]:
        if not os.path.exists(p):
            continue
        c = parts(p)
        if c[0] == ref[0]:
            continue
        print("\n  %s prefix differs from %s" % (p, TARGETS[0]))
        n = min(len(c[0]), len(ref[0]))
        for i in range(n):
            if c[0][i] != ref[0][i]:
                print("    first difference at byte %d: %02x vs %02x" % (i, ref[0][i], c[0][i]))
                lo = max(0, i - 24)
                print("    ref:  %s" % ref[0][lo:i + 24])
                print("    this: %s" % c[0][lo:i + 24])
                break
        else:
            print("    no difference in the first %d bytes (length differs: %d vs %d)"
                  % (n, len(ref[0]), len(c[0])))
