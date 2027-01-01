"""Pair each bplist UIImage with its extracted PNG and test whether the extraction was a
byte-level copy or a re-encode.

If the PNG payload inside the bplist and the standalone .png are byte-identical, the
extraction tool copied bytes. If not, it decoded and re-encoded - which would be a second
encoder in the chain, and worth knowing.
"""

import binascii
import hashlib
import struct

SIG = b"\x89PNG\r\n\x1a\n"


def split(b):
    j = b.find(SIG)
    if j < 0:
        return b, False
    k = b.find(b"IEND", j)
    end = k + 8 if k > 0 else len(b)
    return b[j:end], True


def h(b):
    return hashlib.sha256(b).hexdigest()[:16]


PAIRS = [
    ("1.1.1.1", "icon-check/shared/image", "icon-check/shared/oneoneone-image-decoded.png"),
    ("Cloudflare One", "icon-check/shared/image", None),
    ("Shortcuts", "icon-check/shared/image-5", "icon-check/shared/shortcuts-image-decoded.png"),
    ("Tailscale", "icon-check/shared/image-4", "icon-check/shared/tailscale-image-decoded.png"),
    ("Gemini-354 (root)", "image-2", "image-2.png"),
    ("Gemini-354 (shared)", "icon-check/shared/image", None),
    ("Gemini-450 (shared)", "icon-check/shared/image-2", None),
    ("VisionPro", "icon-check/image-2", None),
    ("AEG EcoHome", "icon-check/root/aeg-ecohome-app-icon.png", None),
]

print("payload hashes (first 16 hex of SHA-256)")
seen = {}
for label, src, dst in PAIRS:
    try:
        raw, wrapped = split(open(src, "rb").read())
    except FileNotFoundError:
        print("  %-22s MISSING %s" % (label, src))
        continue
    hs = h(raw)
    seen.setdefault(hs, []).append(label)
    line = "  %-22s %-44s %s  %dx%d" % (label, src, hs, *struct.unpack(">II", raw[16:24]))
    if dst:
        try:
            d, _ = split(open(dst, "rb").read())
            same = d == raw
            line += "\n  %-22s %-44s %s  %s" % (
                "", dst, h(d), "IDENTICAL to the archived payload" if same else "DIFFERS from it")
        except FileNotFoundError:
            line += "\n  %-22s %-44s MISSING" % ("", dst)
    print(line)

print("\nidentical payloads sharing a hash:")
for k, v in seen.items():
    if len(v) > 1:
        print("  %s -> %s" % (k, ", ".join(v)))

# the two 354 files specifically
a, _ = split(open("image-2", "rb").read())
b, _ = split(open("icon-check/shared/image", "rb").read())
print("\nthe two 354x354 files: %s" % ("byte-identical" if a == b else "differ"))
if a != b:
    n = sum(1 for x, y in zip(a, b) if x != y)
    print("  %d of %d bytes differ" % (n, min(len(a), len(b))))

# and the 450 family: how many distinct pictures
import glob
print("\n450x450 files, by payload hash:")
for p in sorted(glob.glob("icon-check/shared/*") + glob.glob("icon-check/root/*")
                + ["icon-check/image-2"]):
    try:
        raw, _ = split(open(p, "rb").read())
    except Exception:
        continue
    if len(raw) > 24 and struct.unpack(">II", raw[16:24]) == (450, 450):
        print("  %-44s %s" % (p.split("/")[-1], h(raw)))
