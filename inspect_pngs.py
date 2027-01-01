import struct, zlib

def ihdr(path):
    d = open(path, "rb").read()
    assert d[:8] == b"\x89PNG\r\n\x1a\n", path
    w, h, depth, ctype, comp, filt, inter = struct.unpack(">IIBBBBB", d[16:29])
    chunks = []
    i = 8
    while i < len(d):
        ln = struct.unpack(">I", d[i:i+4])[0]
        typ = d[i+4:i+8].decode("latin-1")
        chunks.append((typ, ln))
        i += 12 + ln
    print(path, "bytes", len(d))
    print("  dims %dx%d depth=%d colortype=%d interlace=%d" % (w, h, depth, ctype, inter))
    print("  chunks:", [c[0] for c in chunks])
    return w, h, depth, ctype

for p in ("image-2.png", "official-1024.png"):
    ihdr(p)

try:
    import PIL
    from PIL import Image
    print("PIL", PIL.__version__)
except Exception as e:
    print("no PIL:", e)

try:
    import numpy
    print("numpy", numpy.__version__)
except Exception as e:
    print("no numpy:", e)
