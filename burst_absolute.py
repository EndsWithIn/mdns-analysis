import zipfile, datetime

BIN = 5.0
ONSETS = {
    "33adcaad": (1935.8, [1575.0, 1730.0, 1845.0]),
    "29d76ca1": (1114.9, [0.0, 25.0, 170.0, 1035.0]),
    "706aa5a0": (2630.9, [0.0, 1880.0, 2355.0, 2370.0, 2380.0, 2620.0]),
    "dfa34ca0": (115.6, [30.0, 60.0]),
    "0e3380e2": (81.6, [0.0]),
}
with zipfile.ZipFile("logs.zip") as z:
    mt = {i.filename.rsplit("/", 1)[-1][:8]: datetime.datetime(*i.date_time, tzinfo=datetime.timezone.utc)
          for i in z.infolist() if not i.is_dir()}
rows = []
for k, (span, onsets) in ONSETS.items():
    end = mt[k]; start = end - datetime.timedelta(seconds=span)
    print("%s  window %s .. %s" % (k, start.strftime("%H:%M:%S"), end.strftime("%H:%M:%S")))
    for o in onsets:
        abs_t = start + datetime.timedelta(seconds=o)
        rows.append((abs_t, k, o))
        print("    t=%-7.0f -> %s" % (o, abs_t.strftime("%H:%M:%S")))
rows.sort()
print("\nAll burst onsets in absolute order:")
for abs_t, k, o in rows:
    print("  %s  %s (t+%.0f)" % (abs_t.strftime("%H:%M:%S"), k, o))
