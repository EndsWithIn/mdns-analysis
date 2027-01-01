"""Encoder fingerprint for the Gemini 354 file and the Vision Pro 450 crop.

Two questions:
  1. Does each file's PNG payload carry the same encoder signature (chunk layout,
     zlib header, per-row filter strategy, IDAT chunking)?
  2. Can the IDAT be reproduced byte-for-byte by a standard zlib call? If yes, the
     exact (level, strategy, memLevel) pins the encoder; if no, the encoder is
     non-stock (Apple's ImageIO carries its own deflate).

Also dumps the NSKeyedArchiver wrapper structure of both, which is itself a signature.
"""

import binascii
import io
import struct
import zlib

import numpy as np
from PIL import Image

SIG = b"\x89PNG\r\n\x1a\n"

FILES = [
    ("gemini-354", "image-2"),
    ("visionpro-450", "icon-check/image-2"),
    ("family-tailscale-450", "icon-check/shared/image-4"),
    ("family-shortcuts-450", "icon-check/shared/image-5"),
    ("family-streetview-450", "icon-check/shared/image-3"),
    ("aeg-450", "icon-check/root/aeg-ecohome-app-icon.png"),
]


def payload(b):
    j = b.find(SIG)
    if j < 0:
        return b, False
    k = b.find(b"IEND", j)
    return (b[j:k + 8], True) if k > 0 else (b[j:], True)


def chunks(png):
    out, p = [], 8
    while p + 8 <= len(png):
        ln = struct.unpack(">I", png[p:p + 4])[0]
        typ = png[p + 4:p + 8]
        data = png[p + 8:p + 8 + ln]
        crc = png[p + 8 + ln:p + 12 + ln]
        ok = None
        if len(crc) == 4:
            ok = struct.unpack(">I", crc)[0] == binascii.crc32(typ + data) & 0xFFFFFFFF
        out.append((typ, data, ok))
        p += 12 + ln
        if typ == b"IEND":
            break
    return out


def zlib_header(stream):
    if len(stream) < 2:
        return {}
    cmf, flg = stream[0], stream[1]
    return dict(hex="%02x%02x" % (cmf, flg), cm=cmf & 0x0F, cinfo=cmf >> 4,
                window=1 << ((cmf >> 4) + 8), fdict=bool(flg & 0x20),
                flevel=(flg >> 6) & 3, check=(flg >> 0) & 0x1F)


def rows_filter(raw, w, h, bpp):
    stride = w * bpp
    if len(raw) != h * (stride + 1):
        return None
    return [raw[i * (stride + 1)] for i in range(h)]


def analyse(tag, path):
    raw_file = open(path, "rb").read()
    png, wrapped = payload(raw_file)
    ch = chunks(png)
    types = [c[0].decode("latin-1") for c in ch]
    print("\n=== %s  (%s) ===" % (tag, path))
    print("file %d bytes, %s, PNG payload %d bytes"
          % (len(raw_file), "bplist-wrapped" if wrapped else "bare", len(png)))
    print("chunk order: %s" % " ".join(types))
    bad = [t.decode() for t, _, ok in ch if ok is False]
    print("CRCs bad: %s" % (bad if bad else "none"))

    ihdr = next(c[1] for c in ch if c[0] == b"IHDR")
    w, h, depth, ctype, comp, filt, inter = struct.unpack(">IIBBBBB", ihdr)
    print("IHDR: %dx%d depth %d colour-type %d interlace %d" % (w, h, depth, ctype, inter))
    bpp = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[ctype] * depth // 8

    idats = [c[1] for c in ch if c[0] == b"IDAT"]
    idat = b"".join(idats)
    print("IDAT: %d chunk(s), sizes %s, total %d"
          % (len(idats), [len(x) for x in idats][:12], len(idat)))
    print("zlib header: %s" % zlib_header(idat))
    print("trailing adler32: %s" % idat[-4:].hex())

    try:
        raw = zlib.decompressobj().decompress(idat)
    except Exception as e:
        print("decompress failed: %r" % (e,))
        return None
    print("inflated bytes: %d (expect %d)" % (len(raw), h * (w * bpp + 1)))

    rf = rows_filter(raw, w, h, bpp)
    if rf is None:
        print("row layout unexpected")
    else:
        vals, counts = np.unique(np.array(rf), return_counts=True)
        hist = dict(zip(vals.tolist(), counts.tolist()))
        print("filter bytes per row: %s" % hist)
        # run-length of the filter sequence, so the strategy is visible
        runs, cur, n = [], rf[0], 0
        for v in rf:
            if v == cur:
                n += 1
            else:
                runs.append((cur, n))
                cur, n = v, 1
        runs.append((cur, n))
        pretty = " ".join("%d×%d" % (t, c) for t, c in runs[:14])
        print("filter sequence: %s%s" % (pretty, " ..." if len(runs) > 14 else ""))

    # ---- exact re-encode -----------------------------------------------------
    print("re-encode test (does a stock zlib reproduce these IDAT bytes?)")
    hits = []
    for level in range(10):
        for strategy in (0, 1, 2, 3, 4):
            for mem in (8, 9):
                try:
                    co = zlib.compressobj(level, zlib.DEFLATED, 15, mem, strategy)
                    out = co.compress(raw) + co.flush()
                except Exception:
                    continue
                if out == idat:
                    hits.append((level, strategy, mem))
    if hits:
        for level, strategy, mem in hits:
            print("   EXACT match: level %d, strategy %d, memLevel %d" % (level, strategy, mem))
    else:
        print("   no stock zlib setting reproduced it (custom / tuned deflate)")

    # how close is the best stock attempt?
    best = None
    for level in range(10):
        co = zlib.compressobj(level, zlib.DEFLATED, 15, 8, 0)
        out = co.compress(raw) + co.flush()
        d = abs(len(out) - len(idat))
        if best is None or d < best[1]:
            best = (level, d, len(out))
    print("   closest stock level %d: %d bytes vs %d (delta %d)"
          % (best[0], best[2], len(idat), best[1]))

    # some encoder signature bits that survive re-wrapping
    mtime = next((c[1] for c in ch if c[0] == b"tIME"), None)
    text = [c[1] for c in ch if c[0] in (b"tEXt", b"iTXt", b"zTXt")]
    print("tIME: %s   text chunks: %d   other: %s"
          % (mtime.hex() if mtime else "none", len(text),
             [t for t in types if t not in ("IHDR", "IDAT", "IEND")]))

    im = Image.open(io.BytesIO(png))
    im.load()
    arr = np.asarray(im.convert("RGBA"))
    return dict(tag=tag, w=w, h=h, bpp=bpp, idat=idat, raw=raw, types=types,
                idat_sizes=[len(x) for x in idats], hdr=zlib_header(idat),
                filters=rf, exact=hits, pixels=arr,
                alpha_hash=binascii.crc32(np.ascontiguousarray(arr[:, :, 3]).tobytes()))


res = {}
for tag, path in FILES:
    try:
        r = analyse(tag, path)
        if r:
            res[tag] = r
    except FileNotFoundError:
        print("\n=== %s: %s not present (skipped) ===" % (tag, path))
    except Exception as e:
        print("\n=== %s: failed %r ===" % (tag, e))

print("\n\n=== SIDE BY SIDE ===")
g = res.get("gemini-354")
v = res.get("visionpro-450")
if g and v:
    same = {
        "chunk order": g["types"] == v["types"],
        "zlib header": g["hdr"].get("hex") == v["hdr"].get("hex"),
        "zlib cmf/flg bytes": (g["idat"][:2] == v["idat"][:2]),
        "single IDAT chunk": (len(g["idat_sizes"]) == 1 and len(v["idat_sizes"]) == 1),
        "filter sequence": g["filters"] == v["filters"][:len(g["filters"])],
        "alpha plane identical": (g["w"] == v["w"] and np.array_equal(g["pixels"][:, :, 3],
                                                                      v["pixels"][:g["h"], :g["w"], 3])),
        "same exact-reencode setting": (bool(g["exact"]) and bool(v["exact"]) and g["exact"][0] == v["exact"][0]),
    }
    for k, val in same.items():
        print("  %-30s %s" % (k, "SAME" if val else "differ"))

    # both wrappers are bplist? and how alike
    print("\nwrapper comparison is reported by the strings above; both files start with "
          "the same magic if they share a container.")
