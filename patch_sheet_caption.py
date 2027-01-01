"""Re-label the bottom caption of the finished sheet in place.

The full sheet build walks icon-check/, which no longer fits the run's file budget
(1,185 thumbnails are in the project now). Only the caption changed, so paint over
the caption block and redraw it.
"""

from PIL import Image, ImageDraw, ImageFont

BLACK, GREY = (17, 17, 17), (110, 110, 110)
M = 44
COLS, ROW_H, GAP = 4, 268, 18
rows = 4
y2 = 205 + rows * (ROW_H + GAP) + 4
y3 = y2 + 100
y4 = y3 + 44 + 300 + 92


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


F_S = font(20)
page = Image.open("mask-family-sheet.png").convert("RGB")
dr = ImageDraw.Draw(page)
W = page.size[0]

dr.rectangle([0, y4 + 2, W, page.size[1]], fill=(255, 255, 255))

lines = ["7 distinct pictures share one alpha plane (4843c011fc): AEG EcoHome, Cloudflare One Agent,",
         "1.1.1.1, Shortcuts, Tailscale, Spectrum and Vision Pro (trackId 6502614761, matched against",
         "1,185 store artworks). A store pipeline masks each icon it renders; a local utility did not."]
for i, line in enumerate(lines):
    dr.text((M, y4 + 16 + i * 28), line, font=F_S, fill=BLACK)

page.save("mask-family-sheet.png")
print("relabelled caption at y=%d; sheet now %dx%d" % (y4 + 16, page.size[0], page.size[1]))
