import zipfile, zlib, gzip, io, os, re

z = zipfile.ZipFile("logs.zip")
small = [i for i in z.infolist() if i.file_size < 20000]
os.makedirs("sq", exist_ok=True)
for i in small:
    data = z.read(i.filename)
    name = os.path.basename(i.filename)
    open("sq/" + name, "wb").write(data)
    print("==", name, len(data), data[:16].hex())
    head = data[:16]
    out = None
    if head[:2] == b"\x1f\x8b":
        out = gzip.decompress(data); print("   gzip ok ->", len(out))
    elif head[:4] == b"SQLi":
        print("   plain sqlite")
        out = data
    else:
        for wbits in (15, -15, 31, 47):
            try:
                out = zlib.decompressobj(wbits).decompress(data)
                if out:
                    print("   zlib wbits", wbits, "->", len(out))
                    break
            except Exception as e:
                out = None
    if out is None:
        print("   no decompress; printable strings:")
        s = re.findall(rb"[\x20-\x7e]{6,}", data)[:15]
        for t in s:
            print("    ", t.decode("latin-1"))
    else:
        open("sq/" + name + ".out", "wb").write(out)
        txt = re.findall(rb"[\x20-\x7e]{8,}", out)[:15]
        for t in txt:
            print("    ", t.decode("latin-1")[:160])
