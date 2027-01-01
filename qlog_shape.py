import zipfile, json

with zipfile.ZipFile("logs.zip") as z:
    info = [i for i in z.infolist() if i.filename.endswith("0e3380e2fb0ea48bc0d43f595d902f76171d9fc5.sqlog")][0]
    shown = set()
    with z.open(info) as f:
        for line in f:
            line = line.strip(b"\x1e\n\r")
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            n = ev.get("name", "")
            if n in shown:
                continue
            if n in ("recovery:metrics_updated", "http:frame_created", "recovery:congestion_state_updated",
                     "transport:data_moved", "http:stream_type_set", "connectivity:connection_started",
                     "connectivity:server_list_preferred_address"):
                shown.add(n)
                print("###", n)
                print(json.dumps(ev)[:1200])
                print()
            if len(shown) >= 6:
                break
