import struct
from PIL import Image
import numpy as np

TAG = {0x8769: "ExifIFDPointer", 0x0131: "Software", 0x013B: "Artist", 0x010E: "ImageDescription",
       0x010F: "Make", 0x0110: "Model", 0x0132: "DateTime", 0x9286: "UserComment",
       0x9003: "DateTimeOriginal", 0x9004: "DateTimeDigitized", 0x0112: "Orientation",
       0xA002: "PixelXDimension", 0xA003: "PixelYDimension"}

def read_ifd(blob, base, off, e, depth=0, seen=None):
    if seen is None:
        seen = set()
    if off in seen:
        return
    seen.add(off)
    p = base + off
    if p + 2 > len(blob):
        return
    n = struct.unpack(e + "H", blob[p:p+2])[0]
    for k in range(n):
        o = p + 2 + k*12
        if o + 12 > len(blob):
            return
        tag, typ, cnt = struct.unpack(e + "HHI", blob[o:o+8])
        size = {1:1,2:1,3:2,4:4,5:8,6:1,7:1,8:2,9:4,10:8,11:4,12:8}.get(typ, 1) * cnt
        if size <= 4:
            val = blob[o+8:o+8+size]
        else:
            ptr = struct.unpack(e + "I", blob[o+8:o+12])[0]
            val = blob[base+ptr:base+ptr+size]
        name = TAG.get(tag, "0x%04x" % tag)
        if typ == 2:
            sval = val.split(b"\x00")[0].decode("utf-8", "replace")
        elif typ == 3:
            sval = struct.unpack(e + "H"*cnt, val[:2*cnt])
        elif typ in (4, 9):
            sval = struct.unpack(e + "I"*cnt, val[:4*cnt])
        else:
            sval = val.hex() if len(val) <= 40 else val[:40].hex() + "..."
        print("  " * (depth+1) + "%s = %r" % (name, sval))
        if tag == 0x8769 and typ in (4, 9):
            read_ifd(blob, base, struct.unpack(e + "I", val[:4])[0], e, depth+1, seen)

def dump_exif(path):
    d = open(path, "rb").read()
    i = 8
    exif = None
    while i < len(d):
        ln = struct.unpack(">I", d[i:i+4])[0]
        typ = d[i+4:i+8].decode("latin-1")
        if typ == "eXIf":
            exif = d[i+8:i+8+ln]
            break
        i += 12 + ln
    print("==", path, "eXIf bytes:", None if exif is None else len(exif))
    if not exif:
        return
    base = 6 if exif[:4] == b"Exif" else 0
    e = "<" if exif[base:base+2] == b"II" else ">"
    ifd0 = struct.unpack(e + "I", exif[base+4:base+8])[0]
    read_ifd(exif, base, ifd0, e)

dump_exif("image-2.png")
