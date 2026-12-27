"""T07: stop USB_UART reads and independently observe both RTU stations."""
import argparse
from datetime import datetime, timezone
import json
import threading
import time
import serial

from check_stage3 import CONFIG, ROOT, Stage6, require, request, decode
from slave import open_bus, serve


class Tap:
    def __init__(self, bus):
        self.bus = bus
        self.chunks = []

    def __getattr__(self, name):
        return getattr(self.bus, name)

    def read(self, size):
        data = self.bus.read(size)
        if data:
            self.chunks.append((time.monotonic(), data))
        return data


def analyze(chunks, start, end):
    data = b"".join(chunk for _, chunk in chunks)
    stamps = [time for time, chunk in chunks for _ in chunk]
    events = {"A": [], "B": []}
    pos = 0
    while pos + 8 <= len(data):
        frame = data[pos:pos+8]
        if frame == request(CONFIG[1]):
            response = data[pos+8:pos+17]
            if start <= stamps[pos] < end:
                decode(response, CONFIG[1])
                events["A"].append(stamps[pos])
            pos += 17
        elif frame == request(CONFIG[2]):
            if start <= stamps[pos] < end:
                events["B"].append(stamps[pos])
            pos += 8
        else:
            pos += 1
    result = {}
    for name, times in events.items():
        gaps = [b-a for a, b in zip([start]+times, times+[end])]
        require(len(times) >= 29 and round(max(gaps)*1000, 2) < 2000, "轮询中断 " + name)
        result[name] = dict(count=len(times), max_gap_ms=round(max(gaps)*1000, 2))
    return result


def run(board, bus):
    require(board.upper() != bus.upper(), "串口重复")
    folder = ROOT / "logs" / datetime.now(timezone.utc).strftime("T07-%Y%m%dT%H%M%SZ")
    folder.mkdir(parents=True)
    print(folder, flush=True)
    stream = Stage6()
    stop = threading.Event()
    with open_bus(bus) as physical, (folder/"slave.txt").open("x") as sim, \
            (folder/"board.txt").open("x") as log:
        tap = Tap(physical)
        worker = threading.Thread(target=serve, args=(tap, lambda: "ok", sim, stop.is_set))
        worker.start()

        def observe():
            good = set()
            initial = len(stream.diag)
            deadline = time.monotonic()+15
            with serial.Serial(None, 115200, timeout=2) as uart:
                uart.port, uart.dtr, uart.rts = board, False, False
                uart.open()
                uart.reset_input_buffer()
                uart.read_until(b"\n", 1024)  # allow one partial line at open
                while time.monotonic() < deadline:
                    raw = uart.read_until(b"\n", 1024).decode("ascii").strip()
                    print(datetime.now(timezone.utc).isoformat(), raw, file=log, flush=True)
                    line = stream.unwrap(raw)
                    if line:
                        row = dict(kv.split("=") for kv in line.split()[1:])
                        if row["result"] == "OK":
                            good.add(int(row["id"]))
                    if good == {1, 2} and len(stream.diag) > initial:
                        return
                raise ValueError("未获取两站和 D6 诊断")

        try:
            observe()
            start = time.monotonic()
            print("USB_UART closed", flush=True)
            time.sleep(30)
            end = time.monotonic()
            observe()
        finally:
            stop.set()
            worker.join()
            with (folder/"tap.txt").open("x") as trace:
                for stamp, data in tap.chunks:
                    print(stamp, data.hex(), file=trace)
        result = analyze(tap.chunks, start, end)
        result.update(start=start, end=end, session=stream.session, diagnostics=stream.diag)
        (folder/"summary.json").write_text(json.dumps(result, indent=2), encoding="utf8")
        print("PASS", result)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", required=True)
    parser.add_argument("--bus", required=True)
    args = parser.parse_args()
    run(args.board, args.bus)
