import zipfile, json, collections, datetime

FILES = [
    ("33adcaa", "33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"),
    ("29d76ca", "29d76ca198e895227ebcc819059d99e8ac873ed6.sqlog"),
    ("706aa5a", "706aa5a05c5dd1e598e84853172af41787f223f7.sqlog"),
    ("dfa34ca", "dfa34ca05ccc4f5bb8d00f9493c02c2f0d7ffb8e.sqlog"),
    ("0e3380e", "0e3380e2fb0ea48bc0d43f595d902f76171d9fc5.sqlog"),
]
BIN = 5.0

with zipfile.ZipFile("logs.zip") as z:
    names = {i.filename.rsplit("/", 1)[-1]: i for i in z.infolist()}
    for label, fn in FILES:
        ref = None; refkeys = set()
        dgb = collections.Counter(); first = last = None
        with z.open(names[fn]) as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line.strip(b"\x1e\n\r"))
                except Exception:
                    continue
                if ref is None:
                    for k in ev.keys():
                        if "time" in k or "reference" in k or k in ("dscp", "group_id"):
                            refkeys.add(k)
                    # qlog trace-level reference_time usually on the first event's header
                n = ev.get("name"); t = (ev.get("time") or 0) / 1000.0
                if first is None: first = t
                last = t
                d = ev.get("data") or {}
                if n == "transport:packet_sent":
                    for fr in d.get("frames") or []:
                        if fr.get("frame_type") == "datagram":
                            dgb[int(t // BIN)] += fr.get("length") or 0
        peak = max(dgb.values()) if dgb else 0
        th = peak * 0.10
        on = []
        prev = False
        for b in range(int((last or 0) // BIN) + 1):
            hot = dgb.get(b, 0) / BIN > th / BIN and peak > 0
            if hot and not prev:
                on.append(b * BIN)
            prev = hot
        print(label, "event keys sample:", sorted(refkeys), "span %.1f..%.1f" % (first or 0, last or 0))
        print("   burst onsets (s):", [round(x, 0) for x in on])
