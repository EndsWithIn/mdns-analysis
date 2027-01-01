import zipfile, json

CONNS = ["9f7c6c32", "b841258d", "ea707d5c", "b21ec326", "ee40b001",
         "dfa34ca0", "0e3380e2"]


def load(z, fn, cap=6000):
    evs = []
    with z.open(fn) as f:
        for line in f:
            if not line.strip():
                continue
            try:
                ev = json.loads(line.strip(b"\x1e\n\r"))
            except Exception:
                continue
            if ev.get("name"):
                evs.append(ev)
                if len(evs) > cap and ev.get("name") == "transport:packet_received":
                    break
    return evs


def rows(evs):
    out = []
    for ev in evs:
        t = (ev.get("time") or 0)
        n = ev.get("name")
        d = ev.get("data") or {}
        if n in ("transport:packet_sent", "transport:packet_received"):
            h = d.get("header") or {}
            out.append(dict(us=t, kind="sent" if n.endswith("sent") else "recv",
                            ptype=h.get("packet_type"),
                            frames=[fr.get("frame_type") for fr in d.get("frames") or []],
                            ln=(d.get("raw") or {}).get("length")))
        elif n == "transport:parameters_set":
            out.append(dict(us=t, kind="params", ptype=str(d.get("owner")),
                            frames=[], ln=0))
    return out


with zipfile.ZipFile("logs.zip") as z:
    files = {i.filename.rsplit("/", 1)[-1][:8]: i.filename
             for i in z.infolist() if not i.is_dir()}
    print("%-9s %9s %9s %9s %9s  %s" % ("conn", "params_rem", "last_hs", "first_1RTT", "last_ev", "tail"))
    for k in CONNS:
        r = rows(load(z, files[k]))
        if not r:
            continue
        pr = [p["us"] for p in r if p["kind"] == "params" and p["ptype"] == "remote"]
        pk = [p for p in r if p["kind"] != "params"]
        one = [p["us"] for p in pk if p["ptype"] == "1RTT"]
        hs = [p["us"] for p in pk if p["ptype"] in ("initial", "handshake")]
        p_rem = pr[-1] if pr else None
        l_hs = max(hs) if hs else None
        f_one = min(one) if one else None
        last = r[-1]["us"]
        if f_one is not None:
            hs_before = [x for x in hs if x <= f_one]
            tail = "hs<=1RTT %.3f ms, 1RTT at %.3f ms (delta %.3f ms)" % (
                max(hs_before), f_one, f_one - max(hs_before))
        else:
            tail = "NO 1-RTT; last event %s/%s frames=%s" % (
                r[-1]["kind"], r[-1]["ptype"], ",".join(r[-1]["frames"]))
        f = lambda v: "-" if v is None else "%.3f" % v
        print("%-9s %9s %9s %9s %9s  %s" % (k, f(p_rem), f(l_hs), f(f_one), f(last), tail))
