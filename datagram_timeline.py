import zipfile, json, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TARGET = "33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"
BIN = 5.0
dg_b = collections.Counter(); dg_n = collections.Counter()
recv_b = collections.Counter(); sent_b = collections.Counter()
srtt = collections.defaultdict(list); infl = collections.defaultdict(list)
lost = collections.Counter(); dgmax = None
dg_examples = 0

with zipfile.ZipFile("logs.zip") as z:
    info = [i for i in z.infolist() if i.filename.endswith(TARGET)][0]
    with z.open(info) as f:
        for line in f:
            if not line.strip():
                continue
            try:
                ev = json.loads(line.strip(b"\x1e\n\r"))
            except Exception:
                continue
            n = ev.get("name"); t = (ev.get("time") or 0) / 1000.0
            d = ev.get("data") or {}; b = int(t // BIN)
            if n == "transport:packet_sent":
                sent_b[b] += 1
                for fr in d.get("frames") or []:
                    if fr.get("frame_type") == "datagram":
                        dg_b[b] += fr.get("length") or 0
                        dg_n[b] += 1
            elif n == "transport:packet_received":
                recv_b[b] += 1
            elif n in ("recovery:metrics_updated", "recovery:congestion_state_updated"):
                for k, arr in (("smoothed_rtt", srtt), ("bytes_in_flight", infl)):
                    if d.get(k) is not None:
                        arr[b].append(d[k])
                cl = d.get("cf_lost_packets")
                if isinstance(cl, dict) and cl.get("total") is not None:
                    lost[b] = cl["total"]
print("datagram frames: %d, bytes %d (%.1f MB)"
      % (sum(dg_n.values()), sum(dg_b.values()), sum(dg_b.values()) / 1e6))
print("peak 5s datagram MB/s: %.1f" % (max(dg_b.values()) / BIN / 1e6))
bins = sorted(set(list(sent_b) + list(recv_b)))
xs = [b * BIN for b in bins]
fig, ax = plt.subplots(3, 1, figsize=(13, 8.5), sharex=True)
ax[0].plot(xs, [sent_b[b] / BIN for b in bins], lw=0.7, color="#1f77b4", label="pkts sent/s")
ax[0].plot(xs, [recv_b[b] / BIN for b in bins], lw=0.7, color="#d62728", label="pkts recv/s")
ax[0].set_ylabel("packets/s (5 s bins)"); ax[0].legend(fontsize=8); ax[0].grid(alpha=0.3)
ax[1].plot(xs, [dg_b[b] / BIN / 1e3 for b in bins], lw=0.9, color="#2ca02c")
ax[1].set_ylabel("DATAGRAM payload\nkB/s"); ax[1].grid(alpha=0.3)
ax[2].plot(xs, [max(srtt[b]) if srtt[b] else None for b in bins], lw=0.8, color="#9467bd", label="srtt max")
ax[2].plot(xs, [max(infl[b]) / 1024 if infl[b] else None for b in bins], lw=0.8, color="#ff7f0e", label="inflight max KiB")
ax[2].set_ylabel("ms / KiB"); ax[2].legend(fontsize=8); ax[2].grid(alpha=0.3)
ax[2].set_xlabel("elapsed seconds")
ax[0].set_title("33adcaa….sqlog - packet rate, QUIC DATAGRAM payload, RTT/in-flight")
fig.tight_layout(); fig.savefig("datagram-timeline.png", dpi=130)
print("saved datagram-timeline.png")
