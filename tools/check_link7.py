"""T07 network interruption: record serial data while checking TCP before/after."""
import argparse
import json
import socket
import threading
import time
from datetime import datetime, timezone
import serial
from check_stage3 import ROOT, Check, Stage6, require, open_bus, serve
from check_stage7 import BOARD, request, response


def run(port, bus, local):
    require(port.upper() != bus.upper(), "different ports required")
    folder = ROOT/"logs"/datetime.now(timezone.utc).strftime("T07net-%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    stream, check = Stage6(), Check("T02")
    stop, ready, lost, back = (threading.Event() for _ in range(4))
    probes = []
    failures = []

    def probe():
        try:
            with (folder/"tcp.txt").open("x") as tcp:
                while not stop.is_set():
                    try:
                        with socket.create_connection((BOARD,502),timeout=1,source_address=(local,0)) as sock:
                            q = request(len(probes)+1)
                            sock.sendall(q)
                            response(sock,q,tcp)
                        result = "OK"
                    except OSError as error:
                        result = str(error)
                    probes.append([datetime.now(timezone.utc).isoformat(), result])
                    if result == "OK":
                        if lost.is_set():
                            back.set()
                            break
                        ready.set()
                    elif ready.is_set() and not lost.is_set():
                        if len(probes)>=3 and all(p[1]!="OK" for p in probes[-3:]):
                            print("TCP unavailable",flush=True)
                            lost.set()
                    stop.wait(1)
        except Exception as error:
            failures.append(error)

    with open_bus(bus) as slave, serial.Serial(None,115200,timeout=3) as uart, \
            (folder/"board.txt").open("x") as log, (folder/"slave.txt").open("x") as sim:
        uart.port, uart.dtr, uart.rts = port, False, False
        uart.open()
        uart.reset_input_buffer()
        uart.readline()
        worker = threading.Thread(target=serve,args=(slave,lambda:"ok",sim,stop.is_set))
        monitor = threading.Thread(target=probe)
        worker.start()
        monitor.start()
        deadline = time.monotonic()+360
        offline = {1:0,2:0}
        printed = False
        last_a = None
        max_a_gap = 0
        try:
            while time.monotonic()<deadline:
                if failures:
                    raise failures[0]
                raw = uart.readline().decode("ascii").strip()
                print(datetime.now(timezone.utc).isoformat(), raw, file=log, flush=True)
                line = stream.unwrap(raw)
                if line is None:
                    continue
                check.feed(line)
                fields = dict(f.split("=") for f in line.split()[1:])
                if fields["id"] == "1" and fields["done"] == "1" and fields["result"] == "OK":
                    ms = int(fields["ms"])
                    if last_a is not None:
                        max_a_gap = max(max_a_gap, (ms-last_a) & 0xffffffff)
                    last_a = ms
                if ready.is_set() and check.stage == "normal" and not printed:
                    print("Both stations and TCP ready; disconnect Ethernet for 15 s then restore", flush=True)
                    printed = True
                if back.is_set():
                    break
                if lost.is_set():
                    offline[int(line.split(" id=")[1].split()[0])] += 1
        finally:
            stop.set()
            worker.join()
            monitor.join()
            (folder/"probes.json").write_text(json.dumps(probes,indent=2),encoding="utf8")
    require(back.is_set() and min(offline.values()) >= 3 and not check.errors and
            0 < max_a_gap < 2000 and 0 < check.max_gap < 2000 and stream.diag, "incomplete recovery or interrupted acquisition")
    result = dict(session=stream.session, stations=check.summary(), during_loss=offline,
                  max_a_gap_ms=max_a_gap, max_b_gap_ms=check.max_gap, result="PASS")
    (folder/"summary.json").write_text(json.dumps(result,indent=2),encoding="utf8")
    print(result)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--board",required=True)
    p.add_argument("--bus",required=True)
    p.add_argument("--local",required=True)
    args=p.parse_args()
    run(args.board,args.bus,args.local)
