import zipfile

TOKENS = [
    b'"name":"transport:parameters_set"',
    b'"name":"transport:packet_sent"',
    b'"name":"transport:packet_received"',
    b'"name":"transport:packet_dropped"',
    b'"name":"transport:connection_state_updated"',
    b'"name":"transport:connection_closed"',
    b'"name":"recovery:connection_migration"',
    b'"name":"recovery:metrics_updated"',
    b'"name":"connectivity:connection_started"',
    b'"name":"connectivity:connection_closed"',
    b'"name":"connectivity:connection_state_updated"',
    b'"name":"http3:frame_created"',
    b'"name":"http3:frame_parsed"',
    b'"name":"security:key_updated"',
    b'"handshake_done"',
    b'"packet_type":"handshake"',
    b'"packet_type":"1rtt"',
    b'connection_close',
    b'"error_code"',
    b'Android',
]

z = zipfile.ZipFile("logs.zip")
for info in sorted(z.infolist(), key=lambda i: -i.file_size):
    counts = dict((t, 0) for t in TOKENS)
    size = 0
    with z.open(info) as f:
        while True:
            chunk = f.read(4 << 20)
            if not chunk:
                break
            size += len(chunk)
            for t in TOKENS:
                counts[t] += chunk.count(t)
    name = info.filename.split("/")[-1]
    interesting = {t.decode(): c for t, c in counts.items() if c}
    print("==", name, "bytes", size)
    print("   ", interesting)
