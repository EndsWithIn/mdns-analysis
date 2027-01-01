import zipfile, json, datetime
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

ABORTED = ["9f7c6c32", "b841258d", "ea707d5c", "b21ec326", "ee40b001"]
GOOD = "dfa34ca0"
CLEAN = "0e3380e2"

def load(z, fn):
    evs = []
    with z.open(fn) as f:
        for line in f:
            if not line.strip():
                continue
            try:
                ev = json.loads(line.strip(b"\x1e\n\r"))
            except Exception:
                continue
            if ev.get("name"):
                evs.append(ev)
    return evs

def hexhash(s):
    try:
        return int(s[:8], 16)
    except Exception:
        return 0

def handshake_points(evs, tmax):
    """(t, size, dir, kind, dcid_changed) for the opening exchange."""
    pts = []
    first_dcid = None
    marked = False
    for ev in evs:
        t = (ev.get("time") or 0) / 1000.0
        if t > tmax:
            break
        n = ev.get("name")
        d = ev.get("data") or {}
        if n in ("transport:packet_sent", "transport:packet_received"):
            h = d.get("header") or {}
            ln = (d.get("raw") or {}).get("length")
            if ln is None:
                continue
            dcid = h.get("dcid") or ""
            if first_dcid is None:
                first_dcid = dcid
            new = bool(not marked and dcid != first_dcid and len(dcid) >= 20)
            if new:
                marked = True
            pts.append(dict(t=t, size=ln,
                            dir="out" if n.endswith("sent") else "in",
                            ptype=h.get("packet_type"),
                            frames=[fr.get("frame_type") for fr in d.get("frames") or []],
                            newdcid=new))
        elif n == "transport:parameters_set":
            pts.append(dict(t=t, size=0, dir="mark", ptype="params_" + str(d.get("owner")),
                            frames=[], newdcid=False))
    return pts

def close_points(evs):
    """last 60 ms: close frame + connection_closed."""
    if not evs:
        return []
    end = (evs[-1].get("time") or 0) / 1000.0
    out = []
    for ev in evs:
        t = (ev.get("time") or 0) / 1000.0
        if t < end - 0.15:
            continue
        n = ev.get("name")
        d = ev.get("data") or {}
        if n in ("transport:packet_sent", "transport:packet_received"):
            h = d.get("header") or {}
            out.append(dict(t=t, size=(d.get("raw") or {}).get("length") or 0,
                            dir="out" if n.endswith("sent") else "in",
                            ptype=h.get("packet_type"),
                            frames=[fr.get("frame_type") for fr in d.get("frames") or []]))
        elif n == "connectivity:connection_closed":
            out.append(dict(t=t, size=0, dir="mark", ptype="closed", frames=[]))
    return out

with zipfile.ZipFile("logs.zip") as z:
    files = {i.filename.rsplit("/", 1)[-1][:8]: i.filename for i in z.infolist() if not i.is_dir()}
    data = {}
    for k in ABORTED + [GOOD, CLEAN]:
        data[k] = load(z, files[k])

fig, axes = plt.subplots(7, 1, figsize=(11, 17))
labels = ABORTED + [GOOD, CLEAN]
splits = {}
for k in labels:
    _evs = data[k]
    _pk = [(e.get("time") or 0, (e.get("data") or {}).get("header") or {})
           for e in _evs
           if (e.get("name") or "") in ("transport:packet_sent", "transport:packet_received")]
    _one = [t for t, h in _pk if h.get("packet_type") == "1RTT"]
    if _one:
        _f1 = min(_one)
        _pre = [t for t, h in _pk if t <= _f1 and h.get("packet_type") in ("initial", "handshake")]
        splits[k] = dict(first1rtt=_f1 / 1000.0,
                         last_hs=(max(_pre) / 1000.0) if _pre else None)
    else:
        splits[k] = dict(first1rtt=None, last_hs=(_evs[-1].get("time") or 0) / 1000.0)
for ax, k in zip(axes, labels):
    evs = data[k]
    last_t = (evs[-1].get("time") or 0) / 1000.0
    if k == CLEAN:
        pts = close_points(evs)
        ax.set_xlim(last_t - 0.15, last_t + 0.02)
        title = "%s — clean close (local, code 0), last 150 ms" % k
    else:
        pts = handshake_points(evs, 0.1)
        ax.set_xlim(-0.003, 0.095)
        if k in ABORTED:
            title = "%s — %d events, ends %.1f ms, NO close" % (k, len(evs), last_t * 1000)
        else:
            title = "%s — successful opening (goes on to 1-RTT + DATAGRAM)" % k
    for p in pts:
        if p["dir"] == "mark":
            col = {"params_local": "tab:gray", "params_remote": "tab:green",
                   "closed": "tab:red"}[p["ptype"]]
            ax.axvline(int(p["t"] * 1000) / 1000.0, color=col, lw=1.0,
                       ls="--", alpha=0.9)
            ax.text(p["t"], 1100, p["ptype"].replace("params_", "params\n"),
                    fontsize=6, color=col, rotation=90, va="bottom")
            continue
        y = p["size"] if p["dir"] == "out" else -p["size"]
        col = "tab:blue" if p["dir"] == "out" else "tab:orange"
        marker = "s"
        if "connection_close" in p["frames"]:
            col = "tab:red"
            marker = "X"
        elif "crypto" in p["frames"]:
            marker = "o"
        elif "ack" in p["frames"]:
            marker = "^"
        ax.plot(p["t"], y, marker=marker, color=col, ms=5)
        if p.get("newdcid"):
            ax.annotate("new dcid", (p["t"], y), fontsize=6, color="purple",
                        xytext=(3, 4), textcoords="offset points")
    ax.axhline(0, color="k", lw=0.4)
    if k in ABORTED:
        ax.axvline(int(last_t * 1000) / 1000.0, color="black", lw=1.4, ls=":")
        ax.text(last_t, -1650, " log ends, no close", fontsize=7, color="black",
                rotation=90, va="bottom")
    ax.set_ylim(-1700, 1600)
    if k == CLEAN:
        ax.set_xlabel("absolute seconds", fontsize=7)
    else:
        ax.set_xlabel("seconds from start (t=0 is the first Initial)", fontsize=7)
    ax.set_ylabel("out /\n-in bytes", fontsize=7)
    ax.set_title(title, fontsize=9, loc="left")
    sp = splits[k]
    if sp["first1rtt"] is not None:
        ax.axvline(sp["last_hs"], color="black", lw=1.0, ls="--", alpha=0.8)
        ax.axvline(sp["first1rtt"], color="tab:cyan", lw=1.2, ls="-.", alpha=0.9)
        ax.text(0.995, 0.04,
                "split  last handshake packet %.3f ms  ->  first 1-RTT %.3f ms" % (
                    sp["last_hs"] * 1000, sp["first1rtt"] * 1000),
                transform=ax.transAxes, ha="right", va="bottom", fontsize=6.5,
                color="tab:cyan")
    else:
        ax.text(0.995, 0.04,
                "split  last event %.3f ms (handshake only, never reaches 1-RTT)" % (
                    sp["last_hs"] * 1000),
                transform=ax.transAxes, ha="right", va="bottom", fontsize=6.5,
                color="black")
    ax.grid(alpha=0.25)
    ax.tick_params(labelsize=7)
axes[-1].set_xlabel("absolute seconds (last panel); other panels: seconds from connection start")
handles = [Line2D([], [], color="tab:blue", marker="o", ls="", label="sent (o=crypto, ^=ack, s=other)"),
           Line2D([], [], color="tab:orange", marker="o", ls="", label="received"),
           Line2D([], [], color="tab:purple", ls="", marker="x", label="new dcid (repeat attempt)"),
           Line2D([], [], color="tab:green", ls="--", label="params_set (remote)"),
           Line2D([], [], color="tab:red", marker="X", ls="", label="connection_close"),
           Line2D([], [], color="tab:cyan", ls="-.", label="handshake → 1-RTT split")]
fig.legend(handles=handles, loc="lower center", ncol=3, fontsize=7, frameon=False)
fig.suptitle("QUIC handshake exchange: five aborted probes vs a successful opening and a clean close",
             fontsize=11)
fig.tight_layout(rect=[0, 0.03, 1, 0.97], h_pad=1.8)
fig.savefig("aborted-handshakes.png", dpi=130)
print("wrote aborted-handshakes.png")

# numeric table
print()
print("%-9s %-5s %6s %6s %8s %8s %8s %s" % ("conn", "ev", "sent", "recv",
      "out_B", "in_B", "last_ms", "end-state"))
for k in labels:
    evs = data[k]
    s = r = ob = ib = 0
    for ev in evs:
        n = ev.get("name")
        if n == "transport:packet_sent":
            s += 1; ob += (ev.get("data") or {}).get("raw", {}).get("length") or 0
        elif n == "transport:packet_received":
            r += 1; ib += (ev.get("data") or {}).get("raw", {}).get("length") or 0
    last = (evs[-1].get("time") or 0)
    state = "closed code 0" if any(e.get("name") == "connectivity:connection_closed" for e in evs) \
        else "truncated"
    print("%-9s %-5d %6d %6d %8d %8d %8.1f %s" % (k, len(evs), s, r, ob, ib, last, state))
