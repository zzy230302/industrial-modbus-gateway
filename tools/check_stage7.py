"""T09. Reads only the gateway snapshots. Integrated USB-RS485 station B."""
import argparse
from datetime import datetime, timezone
import json
import socket
import struct
import threading
import time

import serial
from check_stage3 import ROOT, Stage6, require, open_bus, serve
from check_netcheck import BOARD


def request(tid, start=0, count=8, function=3):
    return struct.pack(">HHHBBHH", tid, 0, 6, 1, function, start, count)


def exact(sock, n):
    data = bytearray()
    while len(data) < n:
        part = sock.recv(n-len(data))
        if not part:
            raise ConnectionError("TCP connection closed")
        data.extend(part)
    return bytes(data)


def response(sock, query, log, exception=None):
    header = exact(sock, 7)
    length = int.from_bytes(header[4:6], "big")
    require(header[:4] == query[:4] and header[6] == query[6] and 3 <= length <= 19,
            "MBAP mismatch")
    body = exact(sock, length-1)
    print(datetime.now(timezone.utc).isoformat(), query.hex(), (header+body).hex(),
          file=log, flush=True)
    if exception:
        require(body == bytes([query[7] | 128, exception]), "wrong exception")
        return None
    count = int.from_bytes(query[10:12], "big")
    require(body[:2] == bytes([query[7], 2*count]), "function/size mismatch")
    return list(struct.unpack(">"+"H"*count, body[2:]))


def run(port, bus, local):
    require(port.upper() != bus.upper(), "different ports required")
    folder = ROOT/"logs"/datetime.now(timezone.utc).strftime("T09-%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    stream = Stage6()
    active = threading.Event()
    active.set()
    stop = threading.Event()
    report = {}
    latest = {}
    with open_bus(bus) as slave, serial.Serial(None,115200,timeout=2) as console, \
            (folder/"slave.txt").open("x") as sim, (folder/"board.txt").open("x") as board, \
            (folder/"tcp.txt").open("x") as tcp:
        console.port, console.dtr, console.rts = port, False, False
        console.open()
        console.reset_input_buffer()
        console.readline()
        worker = threading.Thread(target=serve, args=(
            slave, lambda: "ok" if active.is_set() else "timeout", sim, stop.is_set))
        worker.start()

        def connect():
            return socket.create_connection((BOARD,502),timeout=3,source_address=(local,0))

        def compare(sock, tid, state):
            deadline = time.monotonic()+15
            last_seq = max((int(f["seq"]) for f in latest.values()), default=0)
            while time.monotonic() < deadline:
                raw = console.readline().decode("ascii").strip()
                print(datetime.now(timezone.utc).isoformat(), raw, file=board, flush=True)
                line = stream.unwrap(raw)
                if line is None:
                    continue
                fields = dict(item.split("=") for item in line.split()[1:])
                if fields["done"] != "1":
                    continue
                sid = int(fields["id"])
                latest[sid] = fields
                if sid != 2 or 1 not in latest or int(latest[1]["seq"]) <= last_seq:
                    continue
                if int(fields["state"]) != state or latest[1]["state"] != "1":
                    continue
                q = request(tid)
                sock.sendall(q)
                regs = response(sock, q, tcp)
                for i in (1,2):
                    f = latest[i]
                    expected = [int(f["temp"]) & 65535, int(f["rh"]), int(f["state"])]
                    age = min(65535, int(f["age"])//1000)
                    require(regs[4*i-4:4*i-1] == expected and regs[4*i-1] == age,
                            f"snapshot mismatch {i}: {regs} {expected} age={age}")
                print("matched", tid, regs, flush=True)
                return regs
            raise TimeoutError("no matching board state")

        try:
            with connect() as sock:
                report["online"] = compare(sock,1,1)
                q = request(2,4,4,4)
                sock.sendall(q[:5])
                time.sleep(.06)
                sock.sendall(q[5:])
                require(response(sock,q,tcp)==report["online"][4:], "split read mismatch")
                a, b = request(3,7,2), request(4,0,0)
                sock.sendall(a+b)
                response(sock,a,tcp,2)
                response(sock,b,tcp,3)
                active.clear()
                report["offline"] = compare(sock,5,3)
                require(report["offline"][4:6]==report["online"][4:6] and
                        report["offline"][7] >= 3, "stale data changed")
                active.set()
                report["recovered"] = compare(sock,6,1)
            with connect() as again:
                report["reconnected"] = compare(again,7,1)
        finally:
            stop.set()
            worker.join()
    report.update(session=stream.session, result="PASS")
    (folder/"summary.json").write_text(json.dumps(report,indent=2), encoding="utf8")
    print(report)


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--board",required=True)
    ap.add_argument("--bus",required=True)
    ap.add_argument("--local",required=True)
    args = ap.parse_args()
    run(args.board,args.bus,args.local)
