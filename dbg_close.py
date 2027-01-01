import zipfile, json
with zipfile.ZipFile("logs.zip") as z:
    files = {i.filename.rsplit("/",1)[-1][:8]: i.filename for i in z.infolist() if not i.is_dir()}
    with z.open(files["0e3380e2"]) as f:
        evs=[json.loads(l.strip(b"\x1e\n\r")) for l in f if l.strip()]
    evs=[e for e in evs if e.get("name")]
    end=(evs[-1].get("time") or 0)/1000.0
    print("end", end, "n", len(evs))
    for ev in evs[-8:]:
        d=ev.get("data") or {}
        print("%.4f %-32s %s" % ((ev.get("time") or 0)/1000.0, ev.get("name"),
              json.dumps(d)[:160]))
