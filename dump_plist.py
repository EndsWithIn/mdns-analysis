import plistlib

raw = open("image-2", "rb").read()
p = plistlib.loads(raw)
objs = p.get("$objects", [])
print("archiver:", p.get("$archiver"), "version:", p.get("$version"), "nobjects:", len(objs))
for i, o in enumerate(objs):
    if isinstance(o, str):
        s = o if len(o) <= 200 else o[:200] + "..."
        print(i, "STR", repr(s))
    elif isinstance(o, bytes):
        print(i, "BYTES", len(o), o[:32].hex())
    elif isinstance(o, dict):
        d = {}
        for k, v in o.items():
            d[k] = "UID(%d)" % v.data if isinstance(v, plistlib.UID) else (v[:100] + "..." if isinstance(v, str) and len(v) > 100 else v)
        print(i, "DICT", d)
    elif isinstance(o, list):
        print(i, "LIST", o[:10])
    else:
        print(i, type(o).__name__, o)
