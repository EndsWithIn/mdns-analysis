import zipfile, json

with zipfile.ZipFile("logs.zip") as z:
    for i in z.infolist():
        if i.is_dir():
            continue
        evs = []
        max_sat = 0.0
        with z.open(i) as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line.strip(b"\x1e\n\r"))
                except Exception:
                    continue
                if ev.get("name"):
                    evs.append(ev)
                d = ev.get("data") or {}
                if d.get("send_at_time"):
                    max_sat = max(max_sat, d["send_at_time"])
        k = i.filename.rsplit("/", 1)[-1][:8]
        last = evs[-1] if evs else {}
        # last send_at_time in ms-parallel
        print("%s  events=%d  last_time_raw=%s (%.1f s)  max_send_at_time=%.1f s" %
              (k, len(evs), last.get("time"), (last.get("time") or 0) / 1000.0, max_sat))
        tail = []
        for ev in evs[-3:]:
            d = ev.get("data") or {}
            extra = ""
            if ev.get("name") == "transport:packet_sent":
                extra = "%s %s" % ((d.get("header") or {}).get("packet_type"),
                                   [fr.get("frame_type") for fr in d.get("frames") or []])
            elif ev.get("name") == "transport:parameters_set":
                extra = "owner=%s cipher=%s" % (d.get("owner"), d.get("tls_cipher"))
            elif ev.get("name") == "transport:packet_received":
                extra = "%s %s" % ((d.get("header") or {}).get("packet_type"),
                                   [fr.get("frame_type") for fr in d.get("frames") or []])
            tail.append("      %.1f s %-32s %s" % ((ev.get("time") or 0) / 1000.0, ev.get("name"), extra))
        print("\n".join(tail))
