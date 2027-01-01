import zipfile, json

with zipfile.ZipFile("logs.zip") as z:
    rows = []
    for i in z.infolist():
        if i.is_dir():
            continue
        last = 0.0
        retry = 0
        with z.open(i) as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line.strip(b"\x1e\n\r"))
                except Exception:
                    continue
                t = ev.get("time") or 0
                if t > last:
                    last = t
                d = ev.get("data") or {}
                h = d.get("header") or {}
                if h.get("packet_type") == "initial" and h.get("dcil") in (16, 20) and ev.get("name") == "transport:packet_sent":
                    retry += 1
        rows.append((i.filename.rsplit("/", 1)[-1][:8], i.date_time, last / 1000.0, retry))

rows.sort(key=lambda r: r[1])
print("%-9s %-20s %9s %6s %-20s" % ("file", "zip mtime (UTC)", "span_s", "inits", "implied start"))
for k, dt, span, inits in rows:
    import datetime
    end = datetime.datetime(*dt)
    start = end - datetime.timedelta(seconds=span)
    print("%-9s %-20s %9.3f %6d %s" % (k, end.strftime("%H:%M:%S.%f")[:-3], span, inits,
                                       start.strftime("%H:%M:%S.%f")[:-3]))
