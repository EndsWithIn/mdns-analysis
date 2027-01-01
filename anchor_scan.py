import zipfile, json, re, collections

TS_KEYS = ("time", "reference_time", "start_time", "end_time", "send_at_time",
           "trigger_time", "timestamp")
patterns = {
    "iso_datetime": re.compile(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}"),
    "unix_epoch_ms": re.compile(r"\b1[6-9]\d{11}\b"),
    "unix_epoch_s": re.compile(r"\b1[6-9]\d{8}\b"),
    "time_key": re.compile(r'"(time|reference_time|start_time|send_at_time|trigger_time|timestamp)":'),
}

with zipfile.ZipFile("logs.zip") as z:
    fi = [i for i in z.infolist() if not i.is_dir()]
    # 1. all distinct event names, and whether any non-time field exists in a header-ish event
    names = collections.Counter()
    keysets = collections.Counter()
    for i in fi:
        with z.open(i.filename) as f:
            for line in f:
                s = line.strip(b"\x1e\n\r")
                if not s:
                    continue
                if b'"name"' not in s:
                    continue
                m = re.search(rb'"name":"([^"]+)"', s)
                names[m.group(1).decode() if m else "?"] += 1
    print("distinct event names:", len(names))
    for n, c in names.most_common():
        print("  %-40s %d" % (n, c))

    # 2. raw scan for absolute-looking timestamps anywhere in the files
    print()
    for i in fi:
        hits = collections.Counter()
        raw = z.read(i.filename)
        for k, p in patterns.items():
            hits[k] = len(p.findall(raw.decode("latin-1")))
        print(i.filename.rsplit("/", 1)[-1][:8], dict(hits))
