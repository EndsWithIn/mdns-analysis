import zipfile, collections

z = zipfile.ZipFile("logs.zip")
infos = z.infolist()
print("entries:", len(infos))
total = sum(i.file_size for i in infos)
print("uncompressed total:", total)
names = [i.filename for i in infos]
roots = collections.Counter(n.split("/")[0] for n in names)
print("roots:", roots.most_common(10))
for i in infos[:60]:
    print("%10d %s" % (i.file_size, i.filename))
print("...")
for i in infos[-20:]:
    print("%10d %s" % (i.file_size, i.filename))
exts = collections.Counter(n.rsplit(".", 1)[-1].lower() if "." in n.split("/")[-1] else "(none)" for n in names)
print("exts:", exts.most_common(15))
