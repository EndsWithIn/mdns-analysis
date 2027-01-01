import zipfile, json, collections

TARGET = "33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"
ftype = collections.Counter(); flen = collections.Counter(); ex = {}
bins_bytes = collections.Counter()
sent_in_bin = collections.Counter()
with zipfile.ZipFile("logs.zip") as z:
    info = [i for i in z.infolist() if i.filename.endswith(TARGET)][0]
    with z.open(info) as f:
        for line in f:
            if not line.strip():
                continue
            try:
                ev = json.loads(line.strip(b"\x1e\n\r"))
            except Exception:
                continue
            n = ev.get("name")
            t = (ev.get("time") or 0) / 1000.0
            d = ev.get("data") or {}
            if n == "transport:packet_sent":
                b = int(t // 10)
                ln = (d.get("raw") or {}).get("length") or 0
                bins_bytes[b] += ln
                sent_in_bin[b] += 1
                if b * 10 in (1750, 1740, 1870) and b not in ex:
                    ex[b] = ev
print("bin, bytes, pkts, avg")
for b in sorted(bins_bytes, key=lambda b: -bins_bytes[b])[:8]:
    print(" ", b * 10, bins_bytes[b], sent_in_bin[b], round(bins_bytes[b] / sent_in_bin[b], 1))

print()
for b, ev in ex.items():
    d = ev["data"]
    print("\n--- bin", b * 10, "t=", round(ev["time"] / 1000, 2),
          "raw.length", d["raw"]["length"], "type", (d.get("header") or {}).get("packet_type"))
    for fr in (d.get("frames") or [])[:6]:
        print("   frame", fr.get("frame_type"), "len", fr.get("length", fr.get("raw", {}).get("length")))
        print("     keys:", sorted(fr.keys()))
