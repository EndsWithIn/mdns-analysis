# 33adcaa….sqlog — packet rate vs application data

Source: `logs.zip` → `NSIRD_1.1.1.1_wAYNI7/33adcaa….sqlog` (tokio-quiche qlog 0.3, vantage client,
`cloudflareaccess.com`, 354,174 packets sent / 303,100 received over 1935.8 s).
Scripts: `packet_rate_streams.py`, `packet_len_check.py`, `packet_frames_probe.py`,
`datagram_timeline.py`. Figures: `packet-rate-streams.png`, `datagram-timeline.png`.

## What actually carries the bytes

| item | value |
|---|---|
| total sent bytes (sum of `raw.length`) | 282,442,035 (282.4 MB) |
| `datagram` frames | 319,100 frames, **267,326,395 B (267.3 MB, 94.6 % of sent)** |
| `transport:data_moved` (STREAM) | 2,359 events, 130,124 B total |
| other frames | data 258, headers 130, reserved 2, settings 1 |

So the connection is **HTTP/3 DATAGRAM (WebTransport / MASQUE-style)**, not request/response
streams. Every packet in the busy bins is a single 1279-byte datagram frame in a 1320-byte 1-RTT
packet (`raw.length` 1320, one `datagram` frame `length` 1279); ACKs ride alone in 46-byte packets.

## The stream side (top panel of packet-rate-streams.png)

`data_moved` is a **heartbeat**: one bidirectionally-closed stream every 15 s, ~1000 B each,
`from: transport` (server→client application data), stream ids 0,4,8,12,… incrementing by 4,
from t=0.8 s to t=1920.8 s. That explains the steady 1,000 B/15 s line and the flat low-rate
baseline — it is keepalive/probe traffic, and it is why "application→transport payload tiny"
earlier held: the 1.8–50 KB per-file figures were stream bytes only, ignoring datagrams.

## Timeline (datagram-timeline.png, 5 s bins)

| window | packets/s sent/recv | DATAGRAM payload | srtt / in-flight |
|---|---|---|---|
| 0–1300 s | <20, near zero | ~1 kB/s (heartbeat) | 20 ms / <28 KiB |
| 1300–1560 s | short spikes 400–800 | tens of kB/s | rises, spikes to 86 ms |
| **1560–1620 s** | ~1200 | **peak 1.9 MB/s** | srtt spike 92 ms |
| idles to ~1735 s | ~0 | ~0 | 21 ms |
| **1735–1770 s** | **3,900 sent / 2,300 recv** | **4.1 MB/s peak**, plateau 3.3–4.0 MB/s | 1,072 KiB in-flight, loss +546 in one instant |
| 1770–1850 s | ~0 | ~0 | recovers |
| **1850–1890 s** | **~3,000** | **3.1 MB/s plateau** | second in-flight spike, 640 KiB |

Total: 267 MB in three datagram bursts; the largest 10 s bin is t=1750 s at 41.2 MB (38,541
packets, 1,069 B mean). Peak 5 s datagram rate 4.1 MB/s ≈ **33 Mbit/s**.

## Reading it

Bursts, not steady congestion: each burst is preceded by a DATAGRAM-holding queue that builds
in-flight to ~1 MB and, in the 1560 s and 1740 s bursts, is where the 628 lost packets appear
(546 in a single metrics update near 1735 s, i.e. quiche declaring a whole burst lost at once after
the RTT spike). srtt blips 4–5× only at burst onset and falls back within a bin. `cf_lost_bytes`
stays 0 and `congestion_window` stays 2⁶⁴−1 as reported before, so quiche's own loss signal is the
only usable congestion indicator in this log.

## All five completed connections (`datagram_compare.py`, `datagram-compare.png`)

Burst threshold = 10 % of each connection's own peak; "burst s" = 5 s bins above it; "idle" = the rest.

| conn | span s | pkts sent | sent MB | DATAGRAM MB | dgram frames | STREAM B | peak MB/s | burst s | idle % |
|---|---|---|---|---|---|---|---|---|---|
| 33adcaa | 1940 | 354,174 | 282.4 | 267.3 | 319,100 | 130,124 | 4.06 | 85 | 96 |
| 29d76ca | 1115 | 76,033 | 18.5 | 15.1 | 78,104 | 76,548 | 0.24 | 130 | 88 |
| 706aa5a | 2635 | 50,566 | 10.8 | 8.5 | 65,113 | 177,141 | 0.24 | 60 | 98 |
| dfa34ca | 120 | 25,998 | 27.7 | 26.6 | 22,059 | 8,490 | 3.34 | 15 | 88 |
| 0e3380e | 85 | 1,028 | 0.3 | 0.2 | 853 | 6,399 | 0.04 | 5 | 94 |

DATAGRAM share of bytes sent: 94.6 / 81.7 / 78.6 / 96.0 / 80.1 % — the same mechanism in every
connection, only the volume differs by ~1,000×.

Shape, all five: same bimodal split — long near-silent stretch, then one to three short bursts.
- **dfa34ca** is the purest burst: 120 s total, 27.7 MB, single 3.3 MB/s spike at ~60 s, 22,059
datagrams in 15 active seconds, then done. Same 33 Mbit/s ceiling as 33adcaa.
- **33adcaa** bursts twice late (1620 s, 1740 s, 1860 s) at 4.06 MB/s, which is the known ceiling.
- **29d76ca / 706aa5a / 0e3380e** peak at 0.04–0.24 MB/s: same pattern, but on a much slower path
or smaller transfer; their STREAM bytes are relatively larger (77 KB / 177 KB / 6 KB), so on these
the heartbeat/probe streams are a visible share rather than noise.
- Throughput ceiling is invariant across connections (~4 MB/s ≈ 33 Mbit/s), so it is a link/app
limit, not per-connection luck. Idle fraction stays 88–98 % everywhere: these are long-lived idle
tunnels (keepalive every 15 s) with rare bulk DATAGRAM transfers, consistent with Cloudflare Access /
MASQUE-style tunnelling of occasional payloads rather than a data-carrying session.

## Absolute timing of the bursts (`burst_onsets.py`, `burst_clock.py`, `burst_absolute.py`)

The qlog has no wall-clock reference: `trace.configuration` is only `{"time_offset": 0.0}` and every
event carries just a relative `time`. So absolute time was reconstructed the only way available —
each file's zip mtime is the moment its last event was written, i.e. connection end, and
start = mtime − span. (FAT timestamps are 2 s-granular, so treat these as ±2 s.)

| conn | window (UTC) | burst onsets (absolute) |
|---|---|---|
| 706aa5a | 03:06:35 – 03:50:26 | 03:06:35, 03:37:55, 03:45:50, 03:46:05, 03:46:15, 03:50:15 |
| 33adcaa | 03:50:26 – 04:22:42 | 04:16:41, 04:19:16, 04:21:11 |
| 29d76ca | 04:22:49 – 04:41:24 | 04:22:49, 04:23:14, 04:25:39, 04:40:04 |
| 0e3380e | 04:41:28 – 04:42:50 | 04:41:28 |
| dfa34ca | 04:44:08 – 04:46:04 | 04:44:38, 04:45:08 |

**No shared trigger.** Burst onsets never coincide across connections — the nearest pair is
706aa5a's 03:50:15 and 33adcaa's first at 04:16:41, more than 26 min apart. Each connection's bursts
are idiosyncratic to that connection.

**What does line up is the connections themselves.** Placing all ten windows on the reconstructed
timeline gives a rolling handover, each new connection opening within seconds of one closing:

| start | end | conn |
|---|---|---|
| 03:05:32 | 03:06:36 | 9f7c6c32 (aborted) |
| 03:06:35 | 03:50:26 | 706aa5a |
| 03:49:29 | 03:50:26 | b841258d (aborted) |
| 03:50:26 | 04:22:42 | 33adcaa |
| 04:21:38 | 04:22:48 | b21ec326 (aborted) |
| 04:22:49 | 04:41:24 | 29d76ca |
| 04:40:29 | 04:41:30 | ea707d5c (aborted) |
| 04:41:28 | 04:42:50 | 0e3380e |
| 04:42:44 | 04:44:08 | ee40b001 (aborted) |
| 04:44:08 | 04:46:04 | dfa34ca |

Every long-lived connection is bracketed by a short aborted one, and each abort ends at almost
exactly the instant the next real connection starts (03:50:26 for both b841258d's end and
33adcaa's start; 04:22:48/04:22:49; 04:44:08/04:44:08). So the pattern is connection rotation: a
probe/handshake is started beside the live tunnel, fails or is replaced, and the live tunnel hands
over. Bursts are the payload transfers inside whichever tunnel is current, spread independently
over 03:05–04:46 UTC on 2026-11-19.

## Why the aborted handshakes dropped (`aborted_dump.py`, `close_check.py`, `last_events.py`)

**There is no close reason to read: none of the five carries a CONNECTION_CLOSE frame or any close
event at all.** Four of them end right after the server's Handshake packet (and its
`parameters_set`); 9f7c6c32 stops even earlier, after only the server's Initial. None has
`transport:connection_close`, `connectivity:connection_closed`, `transport:packet_dropped` or any
error event. The qlog just stops — the file ends mid-handshake.

| file | events | last event | Retry frame | final in-flight |
|---|---|---|---|---|
| 9f7c6c32 | 15 | packet_sent (INITIAL, ack) t=63.9 ms, no server Handshake | none | 0 |
| b841258d | 19 | parameters_set (remote) t=56.2 ms | none | 1829 |
| ea707d5c | 17 | parameters_set (remote) t=60.4 ms | none | 1829 |
| b21ec326 | 19 | parameters_set (remote) t=69.1 ms | none | 1829 |
| ee40b001 | 19 | parameters_set (remote) t=83.8 ms | none | 1829 |

Contrast: the two completed connections that did close cleanly (706aa5a at 2631.0 s, 0e3380e at
81.6 s) end with `transport:packet_sent` 1-RTT carrying `connection_close` + `padding`, then
`recovery:metrics_updated`, then `connectivity:connection_closed {owner: local, application_code: 0,
reason: ""}` — a graceful local H3 shutdown with code 0. The aborted ones never reach that.

What they do contain, identically in all five:

1. Client sends 2 Initial packets (crypto offset 0 and 1129/1133/1137, i.e. a ~1,560 B ClientHello
   split over two datagrams), dcil 16, no token.
2. Server answers with its Initial (ACK, sometimes + crypto) and no Retry frame. For Initial packets
   2–3 the client re-sends the same ClientHello to a different 20-byte dcid of quiche's `01…` form
   (e.g. `01b4ccf8888e0fd1b7b6a7f8ba8e0fd1b723da13`), while the remote
   `original_destination_connection_id` still reports packet 0's dcid — so this is a repeat attempt
   with a new connection ID, not server-driven address validation.
3. Server returns Initial (ACK + crypto) and Handshake packet (crypto ~900 B: ServerHello,
   EncryptedExtensions, Certificate, CertVerify, Finished) — ≈2,830 B of crypto total.
4. `parameters_set` remote: AES256_GCM, `max_idle_timeout` 56,000 ms, `max_udp_payload_size` 1500,
   `initial_max_streams_bidi` 25,000 (vs the app's 100), active CID limit 2. Server settings applied.
5. Log ends. No 1-RTT packet, no HTTP/3 SETTINGS, no streams, no HANDSHAKE_DONE, no close.

So the abort is not a QUIC or TLS error and not a server rejection (the server completed its side of
the handshake). It is the **local stack abandoning the connection after the server's handshake
flight** (except 9f7c6c32, which dies before the server's Handshake and is fully ACKed at 0) — the
handshake crypto is never finished, and four of five leave 1,829 B in flight that is never ACKed. That
is what a probing/secondary connection torn down by the client looks like: the log is truncated at
close because the connection object was dropped, which is why no close frame exists to report a code.
Inferred cause: supersession/rotation, i.e. the app opened a fresh tunnel and discarded the probe —
consistent with each abort ending 1–2 s before the next long-lived connection starts (04:22:48 →
04:22:49, 04:44:08 → 04:44:08).

Figure: `aborted-handshakes.png` (`aborted_handshake_chart.py`) plots all five probes against dfa34ca0
(a successful opening) and 0e3380e (a clean close), as signed packet length over time.

**Where they diverge:** not in the handshake. All five traces follow the same shape as dfa34ca0 through
the server's Initial + Handshake and the remote `parameters_set` (0.043–0.061 s); only dfa34ca0
continues past ~0.06 s into 1-RTT packets. The divergence is therefore *after* the handshake completes,
not inside it — matching the abandon-on-drop explanation above.

### Exact split timestamps

Per connection, measured from each log's own first event (milliseconds; sub-ms resolution from the qlog
timestamps, so these are exact for the trace even though absolute wall-clock start carries the FAT 2 s
granularity):

| connection | last handshake packet | first 1-RTT packet | gap | outcome |
|---|---|---|---|---|
| 9f7c6c32 | 63.872 (client Initial, ACK only) | — | — | no remote `parameters_set`, never 1-RTT |
| b841258d | 56.171 = log end (remote `parameters_set`) | — | — | stops on the handshake flight |
| ea707d5c | 60.427 = log end (remote `parameters_set`) | — | — | stops on the handshake flight |
| b21ec326 | 69.122 = log end (remote `parameters_set`) | — | — | stops on the handshake flight |
| ee40b001 | 83.784 = log end (remote `parameters_set`) | — | — | stops on the handshake flight |
| dfa34ca0 | 64.659 (received Handshake) | 65.122 | 0.463 ms | completes, goes on to DATAGRAM |
| 0e3380e2 | 63.678 (received Handshake) | 64.033 | 0.355 ms | completes, clean close at 81.612 s |

The four probes that got the server's Handshake all end on the same remote `parameters_set` event, and
they end *there* — no packet is emitted after it. Both successful connections put their first 1-RTT
packet 0.36–0.46 ms after their last handshake packet, so the probes are cut off inside a window
(~0.5 ms) in which a continuation would already have been visible. The chart now marks this per panel:
a black dashed line at the last handshake packet, a dash-dot cyan line at the first 1-RTT packet, with
the two timestamps printed in the corner.
