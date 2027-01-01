"""Fingerprint every file in the icon family, plus the store control, on the encoder
traits that the two known files share.

Traits: bplist UIImage wrapper, chunk order, sRGB intent, eXIf template, pHYs,
iDOT shape, per-row filter bytes, zlib header, IDAT chunking.
"""

import binascii
import glob
import os
import struct
import zlib

import numpy as np

SIG = b"\x89PNG\r\n\x1a\n"


def split(b):
    j = b.find(SIG)
    if j < 0:
        return b, False
    k = b.find(b"IEND", j)
    end = k + 8 if k > 0 else len(b)
    return b[j:end], b[:j] + b[end:] != b"" and j > 0


def chunks(png):
    out, p = [], 8
    while p + 8 <= len(png):
        ln = struct.unpack(">I", png[p:p + 4])[0]
        out.append((png[p + 4:p + 8].decode("latin-1"), png[p + 8:p + 8 + ln]))
        p += 12 + ln
        if png[p - 8:p - 4] == b"IEND":
            break
    return out


def describe(path):
    raw = open(path, "rb").read()
    png, wrapped = split(raw)
    if png[:8] != SIG:
        return dict(name=os.path.basename(path), note="not a PNG (%d bytes)" % len(raw))
    ch = chunks(png)
    d = dict(name=os.path.basename(path), wrapped=wrapped, bytes=len(raw))
    ihdr = next((x[1] for x in ch if x[0] == "IHDR"), b"")
    if len(ihdr) == 13:
        w, h, depth, ctype = struct.unpack(">IIBB", ihdr[:10])
        d["size"] = "%dx%d" % (w, h)
        d["ct"] = ctype
    d["order"] = " ".join(t if t != "IDAT" else "I" for t, _ in ch).replace("I I ", "I ")
    d["counts"] = {t: sum(1 for x, _ in ch if x == t) for t in set(x for x, _ in ch)}
    srgb = next((x[1] for x in ch if x[0] == "sRGB"), None)
    d["sRGB"] = srgb.hex() if srgb else "-"
    phys = next((x[1] for x in ch if x[0] == "pHYs"), None)
    d["pHYs"] = ("%.0f dpi" % (struct.unpack(">I", phys[:4])[0] * 0.0254)) if phys else "-"
    ex = next((x[1] for x in ch if x[0] == "eXIf"), None)
    d["eXIf"] = ("%d B %s" % (len(ex), binascii.crc32(ex[:114]) & 0xFFFFFFFF)) if ex else "-"
    idot = next((x[1] for x in ch if x[0] == "iDOT"), None)
    if idot and len(idot) >= 12:
        a, b, rows = struct.unpack(">III", idot[:12])
        d["iDOT"] = "%d/%d rpp=%s" % (a, b, rows)
    else:
        d["iDOT"] = "-"
    idat = b"".join(x[1] for x in ch if x[0] == "IDAT")
    d["zlib"] = idat[:2].hex() if idat else "-"
    sizes = [len(x[1]) for x in ch if x[0] == "IDAT"]
    d["idat_chunks"] = "16K×%d" % sum(1 for s in sizes if s == 16384) if sizes else "-"
    if wrapped:
        tr = raw[-32:]
        d["objs"] = struct.unpack(">6xBBQQQ", tr)[2]
        d["top"] = struct.unpack(">6xBBQQQ", tr)[3]
        d["wrapper_len"] = len(raw) - len(png)
    else:
        d["objs"] = d["top"] = d["wrapper_len"] = "-"
    # filters
    try:
        rawscan = zlib.decompressobj().decompress(idat)
        bpp = {0: 1, 2: 3, 4: 2, 6: 4}.get(d.get("ct", 6), 4)
        w, h = [int(v) for v in d["size"].split("x")]
        stride = w * bpp
        if len(rawscan) == h * (stride + 1):
            f = rawscan[::stride + 1]
            u = np.unique(np.frombuffer(f, dtype=np.uint8))
            d["filters"] = "all 0" if list(u) == [0] else "mixed %s" % list(u)[:5]
        else:
            d["filters"] = "?"
    except Exception:
        d["filters"] = "?"
    return d


paths = sorted(glob.glob("icon-check/shared/*") + glob.glob("icon-check/root/*")
               + ["icon-check/image-2", "icon-check/extracted.png", "image-2",
                  "official-1024.png"])
rows = []
for p in paths:
    if os.path.isdir(p):
        continue
    try:
        rows.append(describe(p))
    except Exception as e:
        rows.append(dict(name=os.path.basename(p), note="error %r" % (e,)))

HDR = ("name", "size", "wrapped", "order", "sRGB", "pHYs", "iDOT", "filters", "zlib", "objs")
print("%-38s %-9s %-5s %-24s %-4s %-7s %-11s %-6s %-5s %-4s"
      % ("file", "size", "bpl", "chunk order", "sRGB", "pHYs", "iDOT", "filt", "zlib", "objs"))
for r in rows:
    if "note" in r:
        print("%-38s %s" % (r["name"][:38], r["note"]))
        continue
    print("%-38s %-9s %-5s %-24s %-4s %-7s %-11s %-6s %-5s %-4s"
          % (r["name"][:38], r.get("size", "?"), "yes" if r["wrapped"] else "no",
             r["order"][:24], r["sRGB"], r["pHYs"], r["iDOT"], r["filters"],
             r["zlib"], r["objs"]))

# which traits do the two anchors share, and who else has all of them
anchor = "all 0"
print("\ntraits of the two anchored files: bplist yes | order 'IHDR sRGB eXIf pHYs iDOT I IEND' "
      "| sRGB 00 | pHYs 216 dpi | iDOT 2/0 rpp=side/2 | filters all 0 | zlib 7801 | objs 64")
full = [r["name"] for r in rows if "note" not in r
        and r["wrapped"] and r["sRGB"] == "00" and r["pHYs"] == "216 dpi"
        and r["filters"] == anchor and r["zlib"] == "7801" and r["objs"] == 64
        and r["order"].startswith("IHDR sRGB eXIf pHYs iDOT")]
print("\nfiles carrying ALL of those traits (%d):" % len(full))
for n in full:
    print("   %s" % n)
