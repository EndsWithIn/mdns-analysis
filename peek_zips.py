import zipfile

with zipfile.ZipFile("wifiman-support-file.zip") as z:
    print(z.read("wifiman-support-file/log.txt").decode("utf-8", "replace"))

print("=" * 70)
with zipfile.ZipFile("logs.zip") as z:
    for info in z.infolist():
        with z.open(info) as f:
            head = f.read(600)
        print("---", info.filename, info.file_size)
        try:
            print(head.decode("utf-8")[:600].replace("\n", "\\n")[:600])
        except Exception as e:
            print("binary:", head[:64].hex())
