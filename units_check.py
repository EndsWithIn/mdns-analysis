import zipfile, json
with zipfile.ZipFile("logs.zip") as z:
    for i in z.infolist():
        if i.is_dir():
            continue
        with z.open(i) as f:
            first = f.readline()
        k = i.filename.rsplit("/", 1)[-1][:8]
        print(k, first[:400])
        break
    # also: for 33adcaad, compare send_at_time of first packet to its event time
    for i in z.infolist():
        if i.filename.endswith("33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"):
            with z.open(i) as f:
                for line in f:
                    ev = json.loads(line.strip(b"\x1e\n\r"))
                    d = ev.get("data") or {}
                    if d.get("send_at_time") is not None:
                        print("event time", ev["time"], "send_at_time", d["send_at_time"],
                              "ratio", d["send_at_time"] / max(ev["time"], 1e-9))
                        break
