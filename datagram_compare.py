import zipfile, json, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

FILES = [
    ("33adcaa", "33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"),
    ("29d76ca", "29d76ca198e895227ebcc819059d99e8ac873ed6.sqlog"),
    ("706aa5a", "706aa5a05c5dd1e598e84853172af41787f223f7.sqlog"),
    ("dfa34ca", "dfa34ca05ccc4f5bb8d00f9493c02c2f0d7ffb8e.sqlog"),
    ("0e3380e", "0e3380e2fb0ea48bc0d43f595d902f76171d9fc5.sqlog"),
]
BIN = 5.0
rows = []
series = {}

with zipfile.ZipFile("logs.zip") as z:
    names = {i.filename.rsplit("/", 1)[-1]: i for i in z.infolist()}
    for label, fn in FILES:
        dgb = collections.Counter(); dgn = collections.Counter()
        sent_b = collections.Counter(); recv_b = collections.Counter()
        sent_bytes = 0; stream_bytes = 0; dg_total = 0; dg_frames = 0
        pk = 0
        with z.open(names[fn]) as f:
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
                    sent_b[b] += 1; pk += 1
                    sent_bytes += (d.get("raw") or {}).get("length") or 0
                    for fr in d.get("frames") or []:
                        if fr.get("frame_type") == "datagram":
                            ln = fr.get("length") or 0
                            dgb[b] += ln; dgn[b] += 1
                            dg_total += ln; dg_frames += 1
                elif n == "transport:packet_received":
                    recv_b[b] += 1
                elif n == "transport:data_moved":
                    stream_bytes += d.get("length") or 0
        span = max(list(sent_b) + list(recv_b) + [0]) * BIN + BIN
        rates = [dgb.get(int(x // BIN), 0) / BIN / 1e3 for x in range(0, int(span), int(BIN))]
        peak = max(rates) if rates else 0
        thresh = peak * 0.10
        active = [i for i, r in enumerate(rates) if r > thresh and peak > 0]
        idle_frac = 1 - (len(active) * BIN / span if span else 0)
        rows.append(dict(label=label, span=span, pkts=pk, sent_mb=sent_bytes / 1e6,
                         dg_mb=dg_total / 1e6, dg_frames=dg_frames,
                         stream_b=stream_bytes, peak=peak, active_s=len(active) * BIN,
                         idle=idle_frac, bins=len(rates)))
        series[label] = ([i * BIN for i in range(len(rates))], rates)
        print("done", label, flush=True)

print("\n| conn | span s | pkts sent | sent MB | DATAGRAM MB | dgram frames | STREAM B | peak MB/s | burst s | idle % |")
print("|---|---|---|---|---|---|---|---|---|---|")
for r in rows:
    print("| %s | %.0f | %d | %.1f | %.1f | %d | %d | %.2f | %.0f | %.0f |"
          % (r["label"], r["span"], r["pkts"], r["sent_mb"], r["dg_mb"], r["dg_frames"],
             r["stream_b"], r["peak"], r["active_s"], r["idle"] * 100))
    print("        dgram share of sent: %.1f%%" % (100 * r["dg_mb"] / r["sent_mb"] if r["sent_mb"] else 0))

fig, ax = plt.subplots(figsize=(13, 6))
for label, (xs, ys) in series.items():
    ax.plot(xs, ys, lw=0.9, label=label)
ax.set_xlabel("elapsed seconds"); ax.set_ylabel("DATAGRAM payload MB/s (5 s bins)")
ax.set_title("QUIC DATAGRAM rate, five completed connections")
ax.legend(fontsize=8); ax.grid(alpha=0.3)
fig.tight_layout(); fig.savefig("datagram-compare.png", dpi=130)
print("\nsaved datagram-compare.png")
