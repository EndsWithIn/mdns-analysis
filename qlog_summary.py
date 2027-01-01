import zipfile, json, collections

with zipfile.ZipFile("logs.zip") as z:
    for info in z.infolist():
        names = collections.Counter()
        first_t = last_t = None
        dgrams = 0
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
                if not n:
                    continue
                names[n] += 1
                t = ev.get("time")
                if t is not None:
                    first_t = t if first_t is None else first_t
                    last_t = t
        print("---", info.filename.rsplit("/", 1)[-1], info.file_size, "bytes")
        print("   span: %s -> %s" % (first_t, last_t))
        print("   events:", sum(names.values()), names.most_common(8))
