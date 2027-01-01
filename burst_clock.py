import zipfile, datetime, json, collections

BIN = 5.0
SPANS = {"33adcaad": 1935.8, "29d76ca1": 1114.9, "706aa5a0": 2630.9,
         "dfa34ca0": 115.6, "0e3380e2": 81.6,
         "ea707d5c": 60.4, "b841258d": 56.2, "ee40b001": 83.8,
         "9f7c6c32": 63.9, "b21ec326": 69.1}

with zipfile.ZipFile("logs.zip") as z:
    print("%-10s %-20s %-20s %-9s" % ("id", "zip mtime (UTC)", "implied start", "span s"))
    for i in z.infolist():
        if i.is_dir():
            continue
        name = i.filename.rsplit("/", 1)[-1]
        k = name[:8]
        end = datetime.datetime(*i.date_time, tzinfo=datetime.timezone.utc)
        sp = SPANS.get(k)
        start = (end - datetime.timedelta(seconds=sp)) if sp else None
        print("%-10s %-20s %-20s %s" % (k, end.strftime("%Y-%m-%d %H:%M:%S"),
              start.strftime("%H:%M:%S") if start else "-", sp))
