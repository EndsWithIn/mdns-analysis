# mdns analysis — project notes

`datagram-analysis.md` is the source of truth for the qlog packet-rate analysis.
`datagram-analysis.docx` and `datagram-analysis.pdf` are generated from it — edit the `.md`,
never the derived pair.

## Regenerating the .docx / .pdf

Run `regenerate_datagram_report.py` (a file in this project) — it reads and writes in place,
so no copying between repositories is needed:

    run regenerate_datagram_report.py              # datagram-analysis.md
    run regenerate_datagram_report.py other.md     # any other markdown report here

It prints a freshness block (source vs derived mtimes, UTC) and exits non-zero if the source
is missing or too small, or if a derived file ends up older than the source. The PDF writer
is plain-ASCII, so `…` becomes `...` and dashes/arrows/smart quotes are transliterated;
markdown tables are rendered as plain `| a | b |` text rows.

`regenerate-mdns-summary` (script, Default collection) holds the same generator and works the
same way for reports that live in Default, e.g. `mDNSShark-2027-01-01-summary.md`.
