import plistlib

raw = open("image-2", "rb").read()
p = plistlib.loads(raw)
png = p["$objects"][2]
assert png[:8] == b"\x89PNG\r\n\x1a\n", png[:8].hex()
open("image-2.png", "wb").write(png)

import struct
w, h = struct.unpack(">II", png[16:24])
print("png bytes:", len(png), "dims:", w, "x", h)
