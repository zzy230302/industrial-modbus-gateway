"""Station B on a two-wire RTU bus. Only respond to exact read requests."""
import argparse
from datetime import datetime, timezone
from pathlib import Path
import struct
import time

import serial
from read_sensor import packet

MODES = ("ok", "crc", "short", "exception", "timeout")
ROOT = Path(__file__).resolve().parents[1]


def reply(query, mode, station=2, temp=235, rh=550, exception=2):
    if mode not in MODES or not 2 <= station <= 247:
        raise ValueError("模拟站参数错误")
    if len(query) != 8 or query[0] != station or query[1] not in (3, 4):
        return None
    if query[2:6] != b"\x00\x00\x00\x02" or packet(query[:6]) != query:
        return None
    if mode == "timeout":
        return b""
    if mode == "exception":
        return packet(bytes([station, query[1] | 128, exception]))
    # Make malformed samples different so stale-value corruption is visible.
    if mode != "ok":
        temp, rh = 888, 999
    raw = temp if temp >= 0 else 10000 - temp
    data = packet(struct.pack(">BBBHH", station, query[1], 4, raw, rh))
    if mode == "crc":
        return data[:-1] + bytes([data[-1] ^ 1])
    if mode == "short":
        return data[:6]
    return data


def serve(port, choose, log, stop, station=2, temp=235, rh=550, exception=2):
    buf = bytearray()
    # USB may deliver the request in pieces. Ignore foreign traffic, partial
    # packets and local echoes, and never join fragments across long silences.
    last = time.monotonic()
    while not stop():
        chunk = port.read(port.in_waiting or 1)
        if not chunk:
            continue
        now = time.monotonic()
        if now - last > .05:
            buf.clear()
        last = now
        buf.extend(chunk)
        while len(buf) >= 8:
            req = bytes(buf[:8])
            if reply(req, "timeout", station) is None:
                del buf[0]
                continue
            mode = choose()
            data = reply(req, mode, station, temp, rh, exception)
            del buf[:8]
            if data:
                time.sleep(.005)
                if port.write(data) != len(data):
                    raise OSError("模拟站发送不完整")
                port.flush()
            print(datetime.now(timezone.utc).isoformat(), mode, req.hex(), data.hex() or "-",
                  file=log, flush=True)


def open_bus(name):
    return serial.Serial(name, 9600, timeout=.02, write_timeout=.2)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", required=True)
    ap.add_argument("--mode", choices=MODES, default="ok")
    ap.add_argument("--station", type=int, default=2)
    ap.add_argument("--temp-x10", type=int, default=235)
    ap.add_argument("--rh-x10", type=int, default=550)
    ap.add_argument("--exception", type=int, default=2)
    a = ap.parse_args()
    if not (2 <= a.station <= 247 and -9999 <= a.temp_x10 <= 9999
            and 0 <= a.rh_x10 <= 1000 and 1 <= a.exception <= 255):
        ap.error("检查站号、温湿度和异常码")
    try:
        with open_bus(a.port) as port:
            serve(port, lambda: a.mode, None, lambda: False, a.station,
                  a.temp_x10, a.rh_x10, a.exception)
    except KeyboardInterrupt:
        pass
    except OSError as exc:
        ap.error(str(exc))


if __name__ == "__main__":
    main()
