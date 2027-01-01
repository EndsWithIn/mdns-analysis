import plistlib, pprint

raw = open("image-2", "rb").read()
p = plistlib.loads(raw)
print("top keys:", list(p.keys()))
objs = p.get("$objects", [])
print("object count:", len(objs))
for i, o in enumerate(objs):
    if isinstance(o, bytes):
        print("[%d] bytes len=%d head=%s" % (i, len(o), o[:16].hex()))
    elif isinstance(o, dict):
        print("[%d] dict %s" % (i, {k: (type(v).__name__) for k, v in o.items()}))
    else:
        print("[%d] %r" % (i, o))
top = p.get("$top", {})
print("$top:", top)
print("$archiver:", p.get("$archiver"), " $version:", p.get("$version"))
