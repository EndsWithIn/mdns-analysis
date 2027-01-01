import zipfile, json, collections

with zipfile.ZipFile("logs.zip") as z:
    for i in z.infolist():
        if i.is_dir():
            continue
        names = collections.Counter(); closes = []
        last = None
        with z.open(i) as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line.strip(b"\x1e\n\r"))
                except Exception:
                    continue
                n = ev.get("name") or ""
                names[n] += 1
                if "close" in n.lower():
                    closes.append((n, ev.get("data")))
                last = ev
        k = i.filename.rsplit("/", 1)[-1][:8]
        print("%s  events=%d  close_events=%d  last=%s @%.1f" %
              (k, sum(names.values()), len(closes), last.get("name"),
               (last.get("time") or 0) / 1000.0))
        for c in closes[:3]:
            print("    ", c[0], json.dumps(c[1])[:300])
        for nm in sorted(names):
            if any(s in nm for s in ("error", "close", "stateless", "connection")):
                print("     type:", nm, names[nm])
