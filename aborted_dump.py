import zipfile, json

ABORTED = ["ea707d5c989fcff1beaacdaf9be880a10e97adc8.sqlog",
           "b841258de5ef3952a2f601f8c520f2b4790b1136.sqlog",
           "ee40b0010b10da740f52ead64de6a49e4f2eda04.sqlog",
           "9f7c6c322fe7413a13ff048e3a31085132d552e2.sqlog",
           "b21ec326cfabc470a88c6607df541b6dec9c6e89.sqlog"]

with zipfile.ZipFile("logs.zip") as z:
    names = {i.filename.rsplit("/", 1)[-1]: i for i in z.infolist()}
    for fn in ABORTED:
        print("=" * 70)
        print(fn[:8])
        with z.open(names[fn]) as f:
            for line in f:
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line.strip(b"\x1e\n\r"))
                except Exception:
                    continue
                print("  t=%-8.4f %-34s %s" % ((ev.get("time") or 0) / 1000.0,
                      ev.get("name"), json.dumps(ev.get("data"))[:600]))
