import zipfile, collections, os

for zpath in sorted(p for p in os.listdir(".") if p.lower().endswith(".zip")):
    print("=" * 70)
    print(zpath, os.path.getsize(zpath), "bytes")
    try:
        z = zipfile.ZipFile(zpath)
    except Exception as e:
        print("  not a readable zip:", e)
        continue
    infos = z.infolist()
    bad = z.testzip()
    print("  entries:", len(infos), "| uncompressed total:", sum(i.file_size for i in infos),
          "| bad CRC:", bad)
    exts = collections.Counter(
        (n.rsplit(".", 1)[-1].lower() if "." in n.split("/")[-1] else "(none)")
        for n in (i.filename for i in infos))
    print("  exts:", exts.most_common(12))
    roots = collections.Counter(i.filename.split("/")[0] for i in infos)
    print("  roots:", roots.most_common(8))
    for i in infos[:40]:
        print("  %10d %s%s" % (i.file_size, i.filename, " [dir]" if i.is_dir() else ""))
    if len(infos) > 40:
        print("  ... %d more" % (len(infos) - 40))
