import glob, hashlib, plistlib
SIG = b"\x89PNG\r\n\x1a\n"

d = plistlib.loads(open("image-2", "rb").read())
objs = d["$objects"]
print("archiver=%r version=%r objects=%d top=%r"
      % (d.get("$archiver"), d.get("$version"), len(objs), d.get("$top")))
for i, o in enumerate(objs):
    if isinstance(o, bytes):
        s = "<%d bytes>" % len(o)
    elif isinstance(o, plistlib.UID):
        s = "UID(%d)" % o.data
    elif isinstance(o, dict):
        s = "dict(%s)" % ",".join(map(str, o.keys()))
    else:
        s = repr(o)[:120]
    print("  [%d] %s" % (i, s))

for i, o in enumerate(objs):
    if isinstance(o, dict) and o.get("$classname") == "UIImage":
        print("\nUIImage[%d]:" % i)
        for k, v in o.items():
            if isinstance(v, plistlib.UID):
                t = objs[v.data]
                v = "<%d bytes>" % len(t) if isinstance(t, bytes) else (
                    "UID(%d) dict(%s)" % (v.data, ",".join(map(str, t.keys())))
                    if isinstance(t, dict) else "UID(%d) %r" % (v.data, t))
            print("   %-22s %s" % (k, v))

print("\nwrapper comparison:")
for p in ("image-2", "icon-check/shared/image", "icon-check/image-2",
          "icon-check/shared/image-2", "icon-check/shared/image-4",
          "icon-check/shared/image-5", "icon-check/field-test/image"):
    raw = open(p, "rb").read()
    j = raw.find(SIG)
    k = raw.find(b"IEND", j)
    e = k + 8 if k > 0 else len(raw)
    h = hashlib.sha1(raw[:j]).hexdigest()[:10]
    t = hashlib.sha1(raw[e:]).hexdigest()[:10]
    print("  %-38s pre %5d %s  post %4d %s" % (p, j, h, len(raw) - e, t))
