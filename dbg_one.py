import zipfile, json

with zipfile.ZipFile("logs.zip") as z:
    files = {i.filename.rsplit("/",1)[-1][:8]: i.filename for i in z.infolist() if not i.is_dir()}
    fn = files["ea707d5c"]
    with z.open(fn) as f:
        for line in f:
            if not line.strip():
                continue
            ev = json.loads(line.strip(b"\x1e\n\r"))
            n = ev.get("name") or "-"
            d = ev.get("data") or {}
            raw = d.get("raw") or {}
            h = d.get("header") or {}
            print("%-9s t=%-10s rawlen=%s type=%s frames=%s" % (
                n, d.get("time", ev.get("time")), raw.get("length"),
                h.get("packet_type"), [fr.get("frame_type") for fr in d.get("frames") or []][:4]))
