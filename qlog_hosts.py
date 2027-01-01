import zipfile, json, collections, re

with zipfile.ZipFile("logs.zip") as z:
    for info in z.infolist():
        sni, ips, vers = collections.Counter(), collections.Counter(), collections.Counter()
        with z.open(info) as f:
            for line in f:
                line = line.strip(b"\x1e\n\r")
                if not line:
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    continue
                s = line.decode("utf-8", "replace")
                for m in re.findall(r"[a-z0-9.-]+\.(?:com|net|org|io|app|apple\.com)\b", s):
                    sni[m] += 1
                d = ev.get("data") or {}
                for k in ("ip", "server"):
                    if isinstance(d.get(k), str):
                        ips[d[k]] += 1
                if isinstance(d.get("version"), str):
                    vers[d["version"]] += 1
        print("---", info.filename.rsplit("/", 1)[-1])
        print("   hosts:", sni.most_common(5))
        print("   qlog versions:", vers.most_common(3))
