import csv
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

t, srtt, inflight, lost = [], [], [], []
last_lost = None
lost_t = []
with open("srtt_series.tsv") as f:
    for row in csv.DictReader(f, delimiter="\t"):
        ti = float(row["t_s"])
        t.append(ti)
        srtt.append(float(row["srtt_ms"]))
        inflight.append(float(row["inflight"]) if row["inflight"] not in ("None", "") else 0.0)
        li = int(row["lost"]) if row["lost"] not in ("None", "") else (lost[-1] if lost else 0)
        if lost and li > lost[-1]:
            lost_t.append(ti)
        lost.append(li)
        last_lost = ti if lost_t and lost_t[-1] == ti else last_lost

binw = 5.0
nb = int(t[-1] // binw) + 1
acc = [[0.0, 0.0, 0.0, 0] for _ in range(nb)]  # sum t, sum srtt, sum inflight, count
bl = [0] * nb
for ti, si, fi, li in zip(t, srtt, inflight, lost):
    b = min(int(ti // binw), nb - 1)
    acc[b][0] += ti
    acc[b][1] += si
    acc[b][2] += fi
    acc[b][3] += 1
    if li > bl[b]:
        bl[b] = li
xs = [(a[0] / a[3]) if a[3] else b * binw for b, a in enumerate(acc)]
ysr = [(a[1] / a[3]) if a[3] else float("nan") for a in acc]
yinf = [(a[2] / a[3] / 1024) if a[3] else float("nan") for a in acc]

fig, axes = plt.subplots(3, 1, figsize=(13, 10), sharex=True)
axes[0].plot(xs, ysr, lw=0.8, color="#1f77b4")
axes[0].set_ylabel("smoothed RTT (ms)")
axes[0].set_title("33adcaa….sqlog - srtt, in-flight, cumulative loss (5 s bins)")
axes[0].grid(alpha=0.3)

axes[1].plot(xs, yinf, lw=0.8, color="#d62728")
axes[1].set_ylabel("in-flight (KiB)")
axes[1].grid(alpha=0.3)

axes[2].plot(xs, bl, lw=0.9, color="#2ca02c")
axes[2].set_ylabel("lost packets (cumulative)")
axes[2].set_xlabel("elapsed seconds")
axes[2].grid(alpha=0.3)

for ax in axes:
    for lt in lost_t[:40]:
        ax.axvline(lt, color="#999", ls=":", lw=0.6)
fig.tight_layout()
fig.savefig("srtt-inflight-chart.png", dpi=130)

print("saved srtt-inflight-chart.png; bins:", nb, "loss increases:", len(lost_t))
print("first/last loss increase at s:", lost_t[:5], lost_t[-5:] if lost_t else None)
