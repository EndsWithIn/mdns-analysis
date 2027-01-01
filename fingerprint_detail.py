"""Pin down the shared encoder: eXIf diff, iDOT semantics, pHYs meaning, and how far
the two 985-byte NSKeyedArchiver wrappers agree byte for byte.
"""

import difflib
import struct

SIG = b"\x89PNG\r\n\x1a\n"


def split(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8], b[:j] + b[k + 8:]


def chunk(png, want):
    p = 8
    while p + 8 <= len(png):
        ln = struct.unpack(">I", png[p:p + 4])[0]
        typ = png[p + 4:p + 8]
        if typ == want:
            return png[p + 8:p + 8 + ln]
        p += 12 + ln
    return None


g_png, g_wrap = split(open("image-2", "rb").read())
v_png, v_wrap = split(open("icon-check/image-2", "rb").read())

print("=== eXIf, byte by byte ===")
ge, ve = chunk(g_png, b"eXIf"), chunk(v_png, b"eXIf")
print("gemini  : %s" % ge.hex())
print("visionpr: %s" % ve.hex())
diffs = [(i, a, b) for i, (a, b) in enumerate(zip(ge, ve)) if a != b]
print("differing bytes: %d at offsets %s" % (len(diffs), [i for i, _, _ in diffs]))
for i, a, b in diffs:
    print("   offset %3d: gemini 0x%02x -> visionpro 0x%02x" % (i, a, b))

# interpret the two rationals that differ
def rationals(d):
    bo = "<" if d[:2] == b"II" else ">"
    off = struct.unpack(bo + "I", d[4:8])[0]
    n = struct.unpack(bo + "H", d[off:off + 2])[0]
    vals = {}
    for i in range(n):
        e = off + 2 + i * 12
        tag, typ, cnt = struct.unpack(bo + "HHI", d[e:e + 8])
        if typ == 5 and cnt == 1:
            ptr = struct.unpack(bo + "I", d[e + 8:e + 12])[0]
            num, den = struct.unpack(bo + "II", d[ptr:ptr + 8])
            vals[tag] = "%d/%d = %.3f" % (num, den, num / den if den else float("nan"))
        elif typ == 3 and cnt == 1:
            vals[tag] = struct.unpack(bo + "H", d[e + 8:e + 10])[0]
        elif typ == 4 and cnt == 1:
            vals[tag] = "long"
    return vals


print("\nIFD0 values:")
for label, d in (("gemini", ge), ("visionpro", ve)):
    r = rationals(d)
    print("  %-9s XResolution=%s YResolution=%s ResolutionUnit=%s Orientation=%s"
          % (label, r.get(0x011A), r.get(0x011B), r.get(0x0128), r.get(0x0112)))

print("\n=== iDOT ===")
gi, vi = chunk(g_png, b"iDOT"), chunk(v_png, b"iDOT")
for label, d, side in (("gemini 354", gi, 354), ("visionpro 450", vi, 450)):
    w0, w1 = struct.unpack(">II", d[0:8])
    rpp = struct.unpack(">I", d[8:12])[0]
    rest = struct.unpack(">16s", d[12:28])[0]
    print("  %-13s fields %d %d, rows_per_piece %d (side/2 = %d), tail %s"
          % (label, w0, w1, rpp, side // 2, rest.hex()))

print("\n=== pHYs ===")
for label, png in (("gemini", g_png), ("visionpro", v_png)):
    d = chunk(png, b"pHYs")
    x, y, unit = struct.unpack(">IIB", d)
    print("  %-10s %d x %d, unit %d = %s -> %.1f dpi"
          % (label, x, y, unit, "metre" if unit == 1 else "unknown", x * 0.0254))

print("\n=== NSKeyedArchiver wrapper ===")
print("gemini    %d bytes, visionpro %d bytes" % (len(g_wrap), len(v_wrap)))
same = sum(1 for a, b in zip(g_wrap, v_wrap) if a == b)
print("identical bytes at the same offset: %d of %d (%.1f%%)"
      % (same, min(len(g_wrap), len(v_wrap)), 100.0 * same / min(len(g_wrap), len(v_wrap))))
r = difflib.SequenceMatcher(None, g_wrap, v_wrap)
print("sequence-similarity ratio: %.4f" % r.ratio())
ops = [o for o in r.get_opcodes() if o[0] != "equal"]
print("differing runs: %d" % len(ops))
for tag, i1, i2, j1, j2 in ops[:10]:
    print("   %-7s gemini[%d:%d] %r  ->  visionpro[%d:%d] %r"
          % (tag, i1, i2, g_wrap[i1:i2][:40], j1, j2, v_wrap[j1:j2][:40]))

# trailer fields
for label, w in (("gemini", g_wrap), ("visionpro", v_wrap)):
    tr = w[-32:]
    print("%-10s trailer: %s" % (label, tr.hex()))
