"""Offline replay of archived UART and TCP captures. No hardware access."""
import json
import sys
from io import BytesIO, StringIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from check_stage3 import Check, Stage6, require
from check_stage7 import request, response


class Capture(BytesIO):
    recv = BytesIO.read


def replay(case):
    folder = ROOT / "tests/evidence/stage7" / case
    report = json.loads((folder / "summary.json").read_text())
    stream = Stage6()
    check = Check("T02")
    rows = []
    for raw in (folder / "board.txt").read_text().splitlines():
        stamp, body = raw.split(" ", 1)
        line = stream.unwrap(body)
        if line is None:
            continue
        if case == "T07net":
            check.feed(line)
        f = dict(field.split("=") for field in line.split()[1:])
        if rows:
            require(int(f["seq"]) == int(rows[-1][1]["seq"]) + 1, "sequence gap")
        rows.append((stamp, f))
    require(stream.session == report["session"] and stream.diag, "session/diagnostics")
    packets = (folder / "tcp.txt").read_text().splitlines()
    if case == "T09":
        require(len(packets) == 7, "missing transactions")
        ids = range(1, 8)
    else:
        probes = json.loads((folder / "probes.json").read_text())
        ids = [i for i, (_, status) in enumerate(probes, 1) if status == "OK"]
        require(len(ids) == len(packets) and ids[-1] == len(probes), "reconnect")
        require(not check.errors and check.max_gap == report["max_b_gap_ms"]
                and json.loads(json.dumps(check.summary())) == report["stations"], "statistics")
        gap = max(zip(ids, ids[1:]), key=lambda p: p[1]-p[0])
        require(gap[1]-gap[0] >= 4, "missing outage")
        start, end = probes[gap[0]+2][0], probes[gap[1]-1][0]
        for sid in ("1", "2"):
            samples = [(t, int(f["ms"])) for t, f in rows if f["id"] == sid
                       and f["done"] == "1" and f["result"] == "OK"]
            largest = max(b[1]-a[1] for a, b in zip(samples, samples[1:]))
            count = sum(start < t < end for t, _ in samples)
            key = "max_a_gap_ms" if sid == "1" else "max_b_gap_ms"
            require(largest == report[key] and largest < 2000 and count >= 3
                    and count == report["during_loss"][sid], "sampling interrupted")
            print(sid, "max gap ms", largest, "during TCP loss", count)
    for tid, raw in zip(ids, packets):
        stamp, query, reply = raw.split()
        q = request(tid)
        exc = None
        if case == "T09":
            q = {2: request(2, 4, 4, 4), 3: request(3, 7, 2), 4: request(4, 0, 0)}.get(tid, q)
            exc = {3: 2, 4: 3}.get(tid)
        require(bytes.fromhex(query) == q, "query mismatch")
        sock = Capture(bytes.fromhex(reply))
        regs = response(sock, q, StringIO(), exc)
        require(not sock.read(), "trailing bytes")
        if case == "T09" and not exc:
            if tid == 2:
                require(regs == report["online"][4:], "partial read")
                continue
            latest = {f["id"]: f for t, f in rows if t <= stamp and f["done"] == "1"}
            expected = []
            for sid in ("1", "2"):
                f = latest[sid]
                expected.extend([int(f["temp"]) & 65535, int(f["rh"]), int(f["state"]),
                                 min(65535, int(f["age"]) // 1000)])
            key = {1: "online", 5: "offline", 6: "recovered", 7: "reconnected"}[tid]
            require(regs == expected == report[key], "snapshot mismatch")
            require(regs[2] == 1 and regs[6] == (3 if tid == 5 else 1), "state")
    print(case, "PASS", len(rows), "serial reports", len(packets), "TCP transactions")


if __name__ == "__main__":
    replay("T09")
    replay("T07net")
