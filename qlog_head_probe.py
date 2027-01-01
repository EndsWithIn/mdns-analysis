import zipfile, json

with zipfile.ZipFile("logs.zip") as z:
    names = {i.filename.rsplit("/", 1)[-1]: i for i in z.infolist()}
    for fn in ["dfa34ca05ccc4f5bb8d00f9493c02c2f0d7ffb8e.sqlog",
               "33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"]:
        print("=====", fn[:8])
        with z.open(names[fn]) as f:
            for i, line in enumerate(f):
                if i >= 4:
                    break
                s = line.strip(b"\x1e\n\r").decode("utf-8", "replace")
                print(s[:900])
                print("---")
