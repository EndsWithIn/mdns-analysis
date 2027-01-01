import zipfile, json, collections

TARGET = "33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"
keys = collections.Counter()
have_raw = 0; no_raw = 0
tot_raw = 0; tot_hdr = 0
by_type = collections.Counter()
bins = collections.Counter()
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
            if ev.get("name") != "transport:packet_sent":
                continue
            d = ev.get("data") or {}
            for k in d:
                keys[k] += 1
            raw = d.get("raw") or {}
            ln = raw.get("length")
            if ln is None:
                no_raw += 1
                by_type[d.get("header", {}).get("packet_type")] += 1
            else:
                have_raw += 1
                tot_raw += ln
                bins[int((ev.get("time") or 0)/1000.0 // 10)] += ln
print("packet_sent data keys:", keys.most_common())
print("with raw.length:", have_raw, "without:", no_raw, "sum raw bytes:", tot_raw)
print("no-raw packet types:", by_type.most_common())
top = bins.most_common(6)
print("top 10s bins by bytes:", [(b*10, v) for b, v in top])
print("first/last bin:", min(bins), max(bins))
