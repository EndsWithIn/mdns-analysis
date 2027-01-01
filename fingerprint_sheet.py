"""Report sheet: the encoder fingerprint shared by the Gemini 354 file and the Vision Pro
450 crop, with the App Store asset as a control that does NOT share it.
"""

import struct
import io

import numpy as np
from PIL import Image, ImageDraw, ImageFont

SIG = b"\x89PNG\r\n\x1a\n"


def split(b):
    j = b.find(SIG)
    k = b.find(b"IEND", j)
    return b[j:k + 8], b[:j] + b[k + 8:]


G, V = "image-2", "icon-check/image-2"


def font(sz, bold=False):
    for p in ("/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else
              "/System/Library/Fonts/Supplemental/Arial.ttf",
              "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else
              "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"):
        try:
            return ImageFont.truetype(p, sz)
        except Exception:
            pass
    return ImageFont.load_default(size=sz)


F_T, F_H, F_R, F_S, F_SM = font(44, True), font(22, True), font(21), font(19), font(17)

W, H = 1500, 1180
page = Image.new("RGB", (W, H), (255, 255, 255))
dr = ImageDraw.Draw(page)
INK, MUT, BAD, GOOD = (17, 17, 17), (120, 120, 120), (176, 58, 58), (32, 118, 76)
M = 52

dr.text((M, 40), "Same encoder, same tool", font=F_T, fill=INK)
dr.text((M, 100), "The Gemini 354 file and the Vision Pro 450 crop carry an identical PNG encoder "
                  "signature; the App Store asset does not.", font=F_S, fill=MUT)

# ---- the three pictures, small ---------------------------------------------
th = 148
pics = [(Image.open(io.BytesIO(split(open(G, "rb").read())[0])).convert("RGBA"), "Gemini 354"),
        (Image.open(io.BytesIO(split(open(V, "rb").read())[0])).convert("RGBA"), "Vision Pro 450"),
        (Image.open("official-1024.png").convert("RGB"), "App Store 1024")]
x = M
for im, lab in pics:
    bg = Image.new("RGB", (th, th), (255, 255, 255))
    t = im.resize((th, th), Image.LANCZOS)
    bg.paste(t, (0, 0), t if t.mode == "RGBA" else None)
    page.paste(bg, (x, 176))
    dr.rectangle([x, 176, x + th - 1, 176 + th - 1], outline=(215, 215, 215))
    dr.text((x, 176 + th + 10), lab, font=F_R, fill=INK)
    x += th + 34

# ---- trait table -----------------------------------------------------------
g_png, g_wrap = split(open(G, "rb").read())
v_png, v_wrap = split(open(V, "rb").read())
o = open("official-1024.png", "rb").read()

gy, vy, oy = 400, 800, 1100


def ch(png, want):
    p = 8
    while p + 8 <= len(png):
        ln = struct.unpack(">I", png[p:p + 4])[0]
        t = png[p + 4:p + 8]
        if t == want:
            return png[p + 8:p + 8 + ln]
        p += 12 + ln
    return None


def order(png):
    p, out = 8, []
    while p + 8 <= len(png):
        ln = struct.unpack(">I", png[p:p + 4])[0]
        out.append(png[p + 4:p + 8].decode("latin-1"))
        p += 12 + ln
        if out[-1] == "IEND":
            break
    return out


traits = [
    ("container", "bplist NSKeyedArchiver, 64 objects", "yes, 985 bytes",
     "yes, 985 bytes", "none"),
    ("chunk order", "iDOT after pHYs, before IDAT", "same", "same", "no iDOT, has iTXt"),
    ("sRGB intent", "rendering intent byte", "00", "00", "00"),
    ("pHYs", "physical resolution", "216 dpi", "216 dpi", "absent"),
    ("eXIf", "132-byte template", "1 of 2 bytes differ", "1 of 2 bytes differ", "114 B, different"),
    ("iDOT", "Apple parallel-decode table", "2 pieces, rpp 177", "2 pieces, rpp 225", "absent"),
    ("row filters", "per-scanline filter bytes", "all 0", "all 0", "mixed 1, 2, 4"),
    ("zlib header", "deflate window / level", "7801", "7801", "7801"),
    ("IDAT chunking", "size of each IDAT", "16384 B pieces", "16384 B pieces", "16384 B pieces"),
    ("stock zlib?", "reproducible by zlib directly", "no", "no", "no"),
]

dr.text((M, 372), "What each file is made of", font=F_H, fill=INK)
col = [M, M + 560, M + 830, M + 1090]
hdr = ["property", "Gemini 354", "Vision Pro 450", "App Store 1024"]
y = 404
dr.rectangle([M, y - 4, W - M, y + 30], fill=(244, 244, 244))
for i, h in enumerate(hdr):
    dr.text((col[i], y), h, font=F_SM, fill=MUT)
y += 40
for name, note, a, b, c in traits:
    dr.text((col[0], y), name, font=F_R, fill=INK)
    dr.text((col[0] + 150, y + 2), note, font=F_SM, fill=MUT)
    for i, v in enumerate((a, b, c)):
        tone = GOOD if v in ("same", a) and i < 2 else INK
        if i == 2 and v not in ("00", "16384 B pieces", "no"):
            tone = BAD
        dr.text((col[i + 1], y), v, font=F_R, fill=tone)
    y += 34
    dr.line([M, y - 6, W - M, y - 6], fill=(238, 238, 238))

# ---- the verdict -----------------------------------------------------------
y += 10
dr.line([M, y, W - M, y], fill=(210, 210, 210), width=2)
y += 20
dr.text((M, y), "Verdict", font=F_H, fill=INK)
y += 36
lines = [
    ("The two share every encoder trait, and the wrapper is 92% byte-identical - the only differences",
     INK),
    ("are the object-offset numbers and the two eXIf bytes that encode 354 vs 450.", INK),
    ("The App Store asset shares almost none of it: no UIImage wrapper, no pHYs, no iDOT, adaptive",
     INK),
    ("filters. So this signature is added locally, by the same step for both images.", INK),
    ("iDOT plus all-0 filters plus 216 dpi is Apple's ImageIO encoder; NSKeyedArchiver UIImage is how",
     MUT),
    ("an image reaches a property list. Both files came out of one iOS-side archiving path, not the CDN.",
     MUT),
]
for txt, tone in lines:
    dr.text((M, y), txt, font=F_S, fill=tone)
    y += 27

page.save("encoder-fingerprint.png")
print("saved encoder-fingerprint.png %dx%d" % page.size)
print("chunk orders: gemini %s | visionpro %s" % (order(g_png), order(v_png)))
