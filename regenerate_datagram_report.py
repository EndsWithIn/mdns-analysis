"""Rebuild datagram-analysis.docx and datagram-analysis.pdf from datagram-analysis.md.

Runs inside this project, so no copying between repositories is needed:

    run regenerate_datagram_report.py            # the qlog datagram analysis
    run regenerate_datagram_report.py other.md   # any other markdown report here

The .md is the source of truth. Exits non-zero if the source is missing or too
small, or if a derived file ends up older than the source.
"""
import os
import sys
import time
import unicodedata

DEFAULT_MD = "datagram-analysis.md"

MD = sys.argv[1] if len(sys.argv) > 1 and sys.argv[1].strip() else DEFAULT_MD
if not MD.lower().endswith(".md"):
    sys.exit("expected a .md path, got: %s" % MD)
base = MD[:-3]
DOCX = base + ".docx"
PDF = base + ".pdf"

if not os.path.isfile(MD):
    sys.exit("source markdown not found: %s (nothing written; existing derived files left as they were)"
             % MD)

text = open(MD, encoding="utf-8").read()
if len(text.strip()) < 200:
    sys.exit("source markdown looks empty (%d bytes): %s — refusing to overwrite the derived files"
             % (len(text), MD))
lines = text.splitlines()

# --- docx -----------------------------------------------------------------
from docx import Document


def clean(t):
    """Strip inline markdown and transliterate to plain ASCII prose."""
    t = t.replace("**", "").replace("`", "")
    table = {
        "\u2014": "-", "\u2013": "-", "\u2212": "-", "\u2192": "->", "\u2190": "<-",
        "\u2026": "...", "\u2018": "'", "\u2019": "'", "\u201a": "'", "\u201b": "'",
        "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u00ab": '"', "\u00bb": '"',
        "\u00a0": " ", "\u2022": "-", "\u00b7": "-", "\u2032": "'", "\u2033": '"',
        "\u2264": "<=", "\u2265": ">=", "\u00d7": "x", "\u00a9": "(c)", "\u00ae": "(R)",
    }
    for k, v in table.items():
        t = t.replace(k, v)
    out = []
    for ch in t:
        if ord(ch) < 128:
            out.append(ch)
            continue
        base_ch = unicodedata.normalize("NFKD", ch).encode("ascii", "ignore").decode()
        out.append(base_ch if base_ch else "-")
    return "".join(out)


doc = Document()
for line in lines:
    s = line.rstrip()
    if not s.strip():
        continue
    if s.startswith("### "):
        doc.add_heading(clean(s[4:].strip()), level=3)
    elif s.startswith("## "):
        doc.add_heading(clean(s[3:].strip()), level=2)
    elif s.startswith("# "):
        doc.add_heading(clean(s[2:].strip()), level=1)
    elif s.lstrip().startswith(">"):
        p = doc.add_paragraph(clean(s.lstrip().lstrip(">").strip()))
        for r in p.runs:
            r.italic = True
    elif s.startswith("|"):
        doc.add_paragraph(clean(s))
    elif s.lstrip().startswith(("- ", "* ")):
        doc.add_paragraph(clean(s.lstrip()[2:].strip()), style="List Bullet")
    else:
        doc.add_paragraph(clean(s.strip()))
doc.save(DOCX)
print("wrote", DOCX, os.path.getsize(DOCX), "bytes")

# --- pdf (minimal handwritten PDF writer: no reportlab/PIL dependency) ------
PAGE_W, PAGE_H = 612, 792
MARGIN = 40
LEADING = 9.2
FONT_SIZE = 7.6
MAX_W = PAGE_W - 2 * MARGIN
AVG_CHAR_W = 0.5 * FONT_SIZE
CHARS_PER_LINE = int(MAX_W / AVG_CHAR_W)


def wrap(s, width):
    words, out, cur = s.split(), [], ""
    for w in words:
        if len(cur) + len(w) + 1 <= width:
            cur = (cur + " " + w).strip()
        else:
            if cur:
                out.append(cur)
            cur = w[:width]
    if cur:
        out.append(cur)
    return out or [""]


rows = []
for line in lines:
    s = line.rstrip()
    if not s.strip():
        rows.append(("", FONT_SIZE, 0))
        continue
    if s.startswith("# "):
        rows.append((clean(s[2:].strip()), 14, 0))
    elif s.startswith("## "):
        rows.append((clean(s[3:].strip()), 11, 0))
    elif s.lstrip().startswith(">"):
        for w in wrap(clean(s.lstrip().lstrip(">").strip()), CHARS_PER_LINE - 4):
            rows.append((w, 6.9, 12))
    elif s.lstrip().startswith(("- ", "* ")):
        for i, w in enumerate(wrap(clean(s.lstrip()[2:].strip()), CHARS_PER_LINE - 2)):
            rows.append((("\u2022 " if i == 0 else "  ") + w, FONT_SIZE, 8))
    else:
        for w in wrap(clean(s.strip()), CHARS_PER_LINE):
            rows.append((w, FONT_SIZE, 0))


def esc(t):
    return t.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")


pages, cur, y = [], [], PAGE_H - MARGIN
for txt, size, ind in rows:
    step = LEADING if size <= 8 else size + 5
    if y - step < MARGIN:
        pages.append(cur)
        cur, y = [], PAGE_H - MARGIN
    if txt:
        cur.append("BT /F1 %g Tf 1 0 0 1 %g %.1f Tm (%s) Tj ET" % (size, MARGIN + ind, y, esc(txt)))
        cur[-1] = cur[-1].replace("\u2022", "-")
    y -= step
pages.append(cur)

objs = []
objs.append("<< /Type /Catalog /Pages 2 0 R >>")
objs.append(None)
objs.append("<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>")
font_id = 3
first_page_id = 4
page_ids = []
for i, body_lines in enumerate(pages):
    page_id = first_page_id + i * 2
    content_id = page_id + 1
    page_ids.append(page_id)
    stream = "\n".join(body_lines).encode("ascii", "replace")
    objs.append("<< /Type /Page /Parent 2 0 R /MediaBox [0 0 %d %d] /Resources << /Font << /F1 %d 0 R >> >> /Contents %d 0 R >>" % (
        PAGE_W, PAGE_H, font_id, content_id))
    objs.append(("/Length %d >>" % len(stream), stream))

objs[1] = "<< /Type /Pages /Kids [%s] /Count %d >>" % (
    " ".join("%d 0 R" % p for p in page_ids), len(page_ids))

out = bytearray(b"%PDF-1.4\n")
offsets = [0]
for i, o in enumerate(objs, start=1):
    offsets.append(len(out))
    if isinstance(o, tuple):
        header, stream = o
        out += ("%d 0 obj\n" % i).encode()
        out += ("<< /Length %d >>\nstream\n" % len(stream)).encode()
        out += stream
        out += b"\nendstream\nendobj\n"
    else:
        out += ("%d 0 obj\n%s\nendobj\n" % (i, o)).encode()

xref_pos = len(out)
out += ("xref\n0 %d\n" % (len(objs) + 1)).encode()
out += b"0000000000 65535 f \n"
for off in offsets[1:]:
    out += ("%010d 00000 n \n" % off).encode()
out += ("trailer\n<< /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(objs) + 1, xref_pos)).encode()

open(PDF, "wb").write(bytes(out))
print("wrote", PDF, len(out), "bytes,", len(pages), "pages,", len(rows), "lines")

# Freshness check.
def stamp(p):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(os.path.getmtime(p)))


src_t = os.path.getmtime(MD)
stale = []
print("")
print("freshness (UTC):")
print("  source   %s  %s" % (stamp(MD), MD))
for p in (DOCX, PDF):
    is_stale = os.path.getmtime(p) < src_t
    if is_stale:
        stale.append(p)
    state = "STALE - older than the .md" if is_stale else "up to date"
    print("  derived  %s  %s  [%s]" % (stamp(p), p, state))

if stale:
    sys.exit("STALE: %s — regenerate failed or was skipped" % ", ".join(stale))
