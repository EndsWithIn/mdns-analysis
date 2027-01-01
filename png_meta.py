import io, struct
from PIL import Image
import numpy as np

def png_chunks(d):
    i = 8
    out = {}
    while i < len(d):
        ln = struct.unpack(">I", d[i:i+4])[0]
        typ = d[i+4:i+8].decode("latin-1")
        if typ in ("eXIf", "iTXt", "tEXt", "pHYs", "iDOT", "sRGB"):
            out.setdefault(typ, []).append(d[i+8:i+8+ln])
        i += 12 + ln
    return out

raw = open("image-2", "rb").read()
ch = png_chunks(raw)
for k, vals in ch.items():
    for v in vals:
        show = v[:200]
        print(k, len(v), repr(show))

def exif_tags(blob):
    # TIFF block
    if blob[:4] == b"Exif":
        i = 6
    else:
        i = 0
    endian = blob[i:i+2]
    e = "<" if endian == b"II" else ">"
    ifd = struct.unpack(e + "I", blob[i+4:i+8])[0]
    base = i + ifd
    n = struct.unpack(e + "H", blob[base:base+2])[0]
    print("  ifd entries:", n)
    TYPE = {1:1,2:1,3:2,4:4,5:8,7:1,9:4,10:8,11:4,12:8}
    for k in range(n):
        off = base + 2 + k*12
        tag, typ, cnt = struct.unpack(e + "HHI", blob[off:off+8])
        sz = TYPE.get(typ, 1) * cnt
        if sz <= 4:
            val = blob[off+8:off+8+sz]
        else:
            ptr = struct.unpack(e + "I", blob[off+8:off+12])[0]
            val = blob[base+ptr: base+ptr+sz]
        if typ == 2:
            sval = val.split(b"\x00")[0].decode("latin-1", "replace")
        elif typ == 3:
            sval = struct.unpack(e + "H"*cnt, val[:2*cnt])
        elif typ in (4, 9):
            sval = struct.unpack(e + "I"*cnt, val[:4*cnt])
        else:
            sval = val.hex() if len(val) <= 32 else val[:32].hex() + "..."
        print("   tag 0x%04x type %d count %d = %r" % (tag, typ, cnt, sval))

for v in ch.get("eXIf", []):
    print("== eXIf shared image")
    try:
        exif_tags(v)
    except Exception as ex:
        print("  parse fail:", ex, v[:64].hex())

off = open("official-1024.png", "rb").read()
och = png_chunks(off)
for v in och.get("eXIf", []):
    print("== eXIf official")
    try:
        exif_tags(v)
    except Exception as ex:
        print("  parse fail:", ex, v[:64].hex())
for v in och.get("iTXt", []):
    print("== iTXt official:", v[:300])
