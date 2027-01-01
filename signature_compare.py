"""Compare everything a PNG carries besides pixels, between the Gemini 354 file and the
Vision Pro 450 crop, with the store asset as a control.

  * chunk sequence and every ancillary payload byte-for-byte
  * eXIf contents (orientation, software tag if any)
  * iDOT contents (Apple's parallel-decode table: layout reveals encoder build)
  * the bplist NSKeyedArchiver wrapper: key set, class names, trailing bytes
"""

import binascii
import struct

SIG = b"\x89PNG\r\n\x1a\n"

FILES = [
    ("gemini-354", "image-2"),
    ("visionpro-450", "icon-check/image-2"),
    ("store-1024-control", "official-1024.png"),
    ("gemini-extracted", "image-2.png"),
]


def split(b):
    j = b.find(SIG)
    if j < 0:
        return b, False, b""
    k = b.find(b"IEND", j)
    end = k + 8 if k > 0 else len(b)
    return b[j:end], True, b[:j] + b[end:]


def chunks(png):
    out, p = [], 8
    while p + 8 <= len(png):
        ln = struct.unpack(">I", png[p:p + 4])[0]
        typ = png[p + 4:p + 8]
        out.append((typ.decode("latin-1"), png[p + 8:p + 8 + ln]))
        p += 12 + ln
        if typ == b"IEND":
            break
    return out


def exif_fields(d):
    """Tiny TIFF/IFD reader: enough to name the tags present."""
    import io
    from PIL import Image

    try:
        im = Image.open(io.BytesIO(SIG + struct.pack(">I", 13) + b"IHDR" + b"" + b"."),
                        formats=["PNG"])
    except Exception:
        pass
    # walk the TIFF header directly
    if len(d) < 8:
        return {}
    bo = "<" if d[:2] == b"II" else ">"
    off = struct.unpack(bo + "I", d[4:8])[0]
    if off + 2 > len(d):
        return {"note": "offset out of range"}
    n = struct.unpack(bo + "H", d[off:off + 2])[0]
    names = {0x010E: "ImageDescription", 0x010F: "Make", 0x0110: "Model",
             0x0112: "Orientation", 0x011A: "XResolution", 0x011B: "YResolution",
             0x0128: "ResolutionUnit", 0x0131: "Software", 0x0132: "DateTime",
             0x013B: "Artist", 0x8298: "Copyright", 0x9C9B: "XPTitle",
             0xA430: "CameraOwner", 0xA431: "BodySerial", 0xA434: "LensModel",
             0x8769: "ExifIFD", 0x8825: "GPSIFD"}
    found = {}
    for i in range(n):
        e = off + 2 + i * 12
        if e + 12 > len(d):
            break
        tag, typ, cnt = struct.unpack(bo + "HHI", d[e:e + 8])
        val = d[e + 8:e + 12]
        name = names.get(tag, "0x%04X" % tag)
        if typ == 2 and cnt <= 4:
            found[name] = val[:cnt].rstrip(b"\x00").decode("latin-1", "replace")
        elif typ == 3 and cnt == 1:
            found[name] = struct.unpack(bo + "H", val[:2])[0]
        else:
            found[name] = "type %d, count %d" % (typ, cnt)
    return found


def idot_summary(d):
    if len(d) < 28:
        return "short (%d bytes)" % len(d)
    word = struct.unpack(">I", d[0:4])[0]
    pieces = struct.unpack(">I", d[4:8])[0]
    rows_per = struct.unpack(">I", d[8:12])[0]
    parts = []
    for i in range(min(pieces, 8)):
        o = 12 + i * 8
        if o + 8 <= len(d):
            a, b = struct.unpack(">II", d[o:o + 8])
            parts.append((a, b))
    return ("word=%d pieces=%d rows_per_piece=%d first=%s %s"
            % (word, pieces, rows_per, parts[:4], "(total %d bytes)" % len(d)))


def bplist_summary(tail, whole):
    if not whole.startswith(b"bplist00"):
        return "not a bplist"
    info = ["magic bplist00"]
    # trailer: 32 bytes at the end
    tr = whole[-32:]
    off_size, ref_size, num_obj, top_obj, table_off = struct.unpack(">6xBBQQQ", tr)
    info.append("table_off=%d" % table_off)
    info.append("objects=%d top=%d offset_size=%d ref_size=%d" % (num_obj, top_obj, off_size, ref_size))
    info.append("trailer %s" % binascii.hexlify(tr[-8:]).decode())
    for key in (b"$archiver", b"$objects", b"$top", b"$version", b"NSKeyedArchiver",
                b"UIImage", b"UIImageConfiguration", b"UITraitCollection", b"UIKitDidEncode",
                b"UIImageSizeInPixels", b"UIRenderingMode", b"UIImageOrientation"):
        info.append("%s=%s" % (key.decode(), "yes" if key in whole else "no"))
    return "  ".join(info)


for tag, path in FILES:
    try:
        raw = open(path, "rb").read()
    except FileNotFoundError:
        print("\n=== %s: %s MISSING ===" % (tag, path))
        continue
    png, wrapped, tail = split(raw)
    ch = chunks(png)
    print("\n=== %s  %s ===" % (tag, path))
    print("bytes %d, PNG %d, wrapper %d" % (len(raw), len(png), len(tail)))
    print("chunks: %s" % " ".join(t for t, _ in ch))
    for t, d in ch:
        if t in ("sRGB", "pHYs", "gAMA", "cHRM", "iCCP", "iDOT", "eXIf", "tIME"):
            if t == "iDOT":
                print("  iDOT: %s" % idot_summary(d))
            elif t == "eXIf":
                print("  eXIf: %d bytes, %s" % (len(d), exif_fields(d)))
            else:
                print("  %s: %s" % (t, d.hex()))
    if wrapped:
        print("wrapper: %s" % bplist_summary(tail, tail))

# ---- byte-level comparison of the ancillary chunks --------------------------
print("\n\n=== ANCILLARY PAYLOADS, GEMINI vs VISIONPRO ===")
try:
    a = chunks(split(open("image-2", "rb").read())[0])
    b = chunks(split(open("icon-check/image-2", "rb").read())[0])
    ad = {t: d for t, d in a}
    bd = {t: d for t, d in b}
    for t in ("IHDR", "sRGB", "eXIf", "pHYs", "iDOT"):
        if t in ad and t in bd:
            verdict = "IDENTICAL bytes" if ad[t] == bd[t] else "differ"
            print("  %-5s %s  (%d vs %d bytes)" % (t, verdict, len(ad[t]), len(bd[t])))
        else:
            print("  %-5s present in only one file" % t)
    print("  IDAT chunk size pattern: %s vs %s"
          % ([len(d) for t, d in a if t == "IDAT"], [len(d) for t, d in b if t == "IDAT"]))
except FileNotFoundError as e:
    print("  missing: %r" % (e,))
