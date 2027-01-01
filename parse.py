import struct, sys, collections

path = "mDNSShark-2026-11-15-051708.pcap"
data = open(path, "rb").read()
magic = data[:4]
print("magic", magic.hex(), "size", len(data))
if magic == b"\xd4\xc3\xb2\xa1":
    endian = "<"; frac = "us"
elif magic == b"\xa1\xb2\xc3\xd4":
    endian = ">"; frac = "us"
elif magic == b"\x4d\x3c\xb2\xa1":
    endian = "<"; frac = "ns"
else:
    endian = ">"; frac = "ns"
ver_major, ver_minor, tz, sig, snaplen, network = struct.unpack(endian + "HHiIII", data[4:24])
print("pcap", ver_major, ver_minor, "snaplen", snaplen, "linktype", network)
ts_sec0, ts_usec0, incl, orig = struct.unpack(endian + "IIII", data[24:40])
print("first ts", ts_sec0, ts_usec0, "incl", incl, "orig", orig)
print("first ip ver", data[40] >> 4)

off = 24
pkts = []
while off + 16 <= len(data):
    ts, tus, incl, orig = struct.unpack(endian + "IIII", data[off:off+16])
    off += 16
    body = data[off:off+incl]
    off += incl
    pkts.append((ts + tus/1e6, body, orig, incl))
print("packets", len(pkts))
print("trailing bytes", len(data) - off)
