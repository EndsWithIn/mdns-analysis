import zipfile, json, collections
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

TARGET = "33adcaad2d2d024f988a74ccc41ed6212e2d606a.sqlog"
sent, recv, moved = [], [], []          # (t_s, size)
stream_bytes = collections.Counter()    # stream_id -> app->transport bytes
stream_dir = collections.Counter()      # (stream_id, from) -> bytes
frames = collections.Counter()          # frame_type -> count
first_last = {}

with zipfile.ZipFile("logs.zip") as z:
    info = [i for i in z.infolist() if i.filename.endswith(TARGET)][0]
    with z.open(info) as f:
        for line in f:
            line = line.strip(b"\x1e\n\r")
            if not line:
                continue
            try:
                ev = json.loads(line)
            except Exception:
                continue
            n = ev.get("name"); d = ev.get("data") or {}
            t = (ev.get("time") or 0.0) / 1000.0
            if n == "transport:packet_sent":
                sent.append((t, (d.get("raw") or {}).get("length") or d.get("length") or 0))
            elif n == "transport:packet_received":
                recv.append((t, (d.get("raw") or {}).get("length") or d.get("length") or 0))
            elif n == "transport:data_moved":
                ln = d.get("length") or 0
                sid = d.get("stream_id")
                moved.append((t, ln))
                stream_bytes[sid] += ln
                stream_dir[(sid, d.get("from"))] += ln
                k = ("stream", sid)
                lo, hi = first_last.get(k, (t, t))
                first_last[k] = (min(lo, t), max(hi, t))
            elif n == "http:frame_created":
                fr = d.get("frame") or {}
                frames[fr.get("frame_type")] += 1

def rate(events, binw=10.0):
    if not events:
        return [], []
    nb = int(max(e[0] for e in events) // binw) + 1
    tot = [0] * nb
    for t, ln in events:
        tot[min(int(t // binw), nb - 1)] += ln or 0
    xs = [(b + 0.5) * binw for b in range(nb)]
    return xs, [v * 8 / binw / 1000.0 for v in tot]  # kbit/s

xs, ys = rate(sent)
_, yr = rate(recv)

fig, axes = plt.subplots(2, 1, figsize=(13, 7.5), sharex=True)
axes[0].plot(xs, ys, lw=0.7, color="#1f77b4", label="sent")
axes[0].plot(xs, yr, lw=0.7, color="#d62728", label="received")
axes[0].set_ylabel("kbit/s (10 s bins)")
axes[0].set_title("33adcaa….sqlog - packet rate, and app data per stream")
axes[0].legend(loc="upper left", fontsize=8)
axes[0].grid(alpha=0.3)

mt = [m[0] for m in moved]
mb = [m[1] for m in moved]
axes[1].plot(mt, mb, lw=0.0, marker="o", ms=3, color="#2ca02c")
axes[1].set_ylabel("app->transport bytes (per event)")
axes[1].set_xlabel("elapsed seconds")
axes[1].grid(alpha=0.3)
fig.tight_layout()
fig.savefig("packet-rate-streams.png", dpi=130)

print("stream_id  bytes_app_to_transport  first..last (s)")
for sid, b in stream_bytes.most_common():
    lo, hi = first_last.get(("stream", sid), (0, 0))
    print("  %-8s %8d  %.1f .. %.1f" % (sid, b, lo, hi))
print("by direction:", sorted(stream_dir.items(), key=lambda kv: -kv[1])[:8])
print("http frames:", frames.most_common(8))
print("packets: sent %d recv %d | data_moved events %d, total %d bytes"
      % (len(sent), len(recv), len(moved), sum(b for _, b in moved)))
print("peak sent kbit/s %.0f  peak recv %.0f" % (max(ys or [0]), max(yr or [0])))
print("saved packet-rate-streams.png")
