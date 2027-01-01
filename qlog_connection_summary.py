import zipfile, json, collections

rows = []
with zipfile.ZipFile("logs.zip") as z:
    for info in z.infolist():
        name = info.filename.rsplit("/", 1)[-1]
        st = {"min_rtt": None, "srtt": None, "rttvar": None, "cwnd": None, "inflight": None,
              "lost_pkts": None, "lost_bytes": None, "sent": 0, "recv": 0,
              "app_bytes": collections.Counter(), "streams": set(), "settings": [],
              "cc": [], "span": 0.0}
        with z.open(info) as f:
            for line in f:
                line = line.strip(b"\x1e\n\r")
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                n = ev.get("name")
                d = ev.get("data") or {}
                if ev.get("time"):
                    st["span"] = max(st["span"], ev["time"])
                if n == "recovery:metrics_updated":
                    for k, j in (("min_rtt", "min_rtt"), ("srtt", "smoothed_rtt"), ("rttvar", "rtt_variance"),
                                 ("cwnd", "congestion_window"), ("inflight", "bytes_in_flight")):
                        v = d.get(j)
                        if isinstance(v, (int, float)):
                            st[k] = v
                    lp = d.get("cf_lost_packets") or (d.get("lost_packets") if isinstance(d.get("lost_packets"), dict) else None)
                    lb = d.get("cf_lost_bytes") or (d.get("lost_bytes") if isinstance(d.get("lost_bytes"), dict) else None)
                    if isinstance(lp, dict):
                        st["lost_pkts"] = lp.get("total", st["lost_pkts"])
                    if isinstance(lb, dict):
                        st["lost_bytes"] = lb.get("total", st["lost_bytes"])
                elif n == "transport:packet_sent":
                    st["sent"] += 1
                elif n == "transport:packet_received":
                    st["recv"] += 1
                elif n == "recovery:congestion_state_updated":
                    if d.get("new"):
                        st["cc"].append(d["new"])
                elif n == "http:stream_type_set":
                    st["streams"].add((d.get("stream_id"), d.get("stream_type")))
                elif n == "http:frame_created":
                    fr = d.get("frame") or {}
                    if fr.get("frame_type") == "settings" and not st["settings"]:
                        st["settings"] = [s.get("name") for s in fr.get("settings", [])][:8]
                elif n == "transport:data_moved":
                    st["app_bytes"][d.get("from")] += d.get("length") or 0
        rows.append((name, info.file_size, st))

lines = []
lines.append("| file | bytes | packets sent | packets recv | ms span | min RTT (ms) | srtt | lost pkts | lost bytes | final cwnd | in flight | streams | app->transport bytes |")
lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
for name, size, st in rows:
    lines.append("| %s | %d | %d | %d | %.0f | %s | %s | %s | %s | %s | %s | %d | %s |" % (
        name[:10], size, st["sent"], st["recv"], st["span"],
        st["min_rtt"], st["srtt"], st["lost_pkts"], st["lost_bytes"], st["cwnd"], st["inflight"],
        len(st["streams"]), st["app_bytes"].get("application", 0)))

for name, size, st in rows:
    lines.append("")
    lines.append("**%s**" % name)
    lines.append("  congestion states: %s" % (collections.Counter(st["cc"]).most_common()))
    lines.append("  settings names: %s" % st["settings"])
    lines.append("  streams: %s" % sorted(st["streams"]))

out = "\n".join(lines)
open("qlog-connection-summary.md", "w").write("# qlog connection summary (logs.zip)\n\n" + out + "\n")
print(out[:6000])
