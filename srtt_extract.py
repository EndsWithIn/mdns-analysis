import zipfile, json

TARGET = "33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"
rows = []  # (time_ms, srtt, min_rtt, inflight, cwnd, lost_pkts)
with zipfile.ZipFile("logs.zip") as z:
    info = [i for i in z.infolist() if i.filename.endswith(TARGET)][0]
    with z.open(info) as f:
        for line in f:
            line = line.strip(b"\x1e\n\r")
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            if ev.get("name") != "recovery:metrics_updated":
                continue
            d = ev.get("data") or {}
            s = d.get("smoothed_rtt")
            if s is None:
                continue
            lp = d.get("cf_lost_packets")
            rows.append((ev.get("time", 0.0) / 1000.0, s, d.get("min_rtt"),
                         d.get("bytes_in_flight"), d.get("congestion_window"),
                         lp.get("total") if isinstance(lp, dict) else None))

print("samples:", len(rows))
if rows:
    print("t range s: %.1f .. %.1f" % (rows[0][0], rows[-1][0]))
    sr = [r[1] for r in rows]
    print("srtt min/med/max: %.2f / %.2f / %.2f" % (min(sr), sorted(sr)[len(sr)//2], max(sr)))
    inf = [r[3] for r in rows if r[3] is not None]
    print("inflight min/med/max:", min(inf), sorted(inf)[len(inf)//2], max(inf))
    lost = [r[5] for r in rows if r[5] is not None]
    print("lost total final:", lost[-1] if lost else None)

with open("srtt_series.tsv", "w") as out:
    out.write("t_s\tsrtt_ms\tmin_rtt_ms\tinflight\tcwnd\tlost\n")
    for r in rows:
        out.write("%.3f\t%s\t%s\t%s\t%s\t%s\n" % r)
print("wrote srtt_series.tsv")
