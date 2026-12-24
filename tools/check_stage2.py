"""Capture 100 consecutive STM32 reports. No writes to the serial port."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
import re
import sys
import time

import serial
from read_sensor import decode

ROOT = Path(__file__).resolve().parents[1]
GOLD = json.loads((ROOT / "tests/golden/zhongsheng.json").read_bytes())
REPORT = re.compile(r"S2 seq=(\d+) tx=([A-F0-9]{16}) rx=([A-F0-9]{18}) temp_x10=(-?\d+) rh_x10=(\d+)")


def validate(text, previous):
    match = REPORT.fullmatch(text)
    if not match:
        raise ValueError("板端报错、复位或行格式不符")
    seq, tx, rx, temp, rh = match.groups()
    seq = int(seq)
    if seq < 1 or (previous is not None and seq != previous + 1):
        raise ValueError("序号跳变或重复")
    if bytes.fromhex(tx) != bytes.fromhex(GOLD["tx"]):
        raise ValueError("请求与电脑基准不一致")
    data = decode(bytes.fromhex(rx), GOLD["config"])
    if (int(temp) / 10, int(rh) / 10) != (data["temp_c"], data["rh_percent"]):
        raise ValueError("板端换算与原始响应不一致")
    return seq


def capture(port, log):
    previous = None
    started = time.monotonic()
    count = 0
    while count < 100:
        raw = port.read_until(b"\n", 800)
        line = raw.decode("ascii", errors="replace").rstrip("\r\n")
        print(datetime.now(timezone.utc).isoformat(), line, file=log, flush=True)
        print(line, flush=True)
        if not raw.endswith(b"\n"):
            raise ValueError("串口超时或行不完整")
        if previous is None and line == "BOOT stage2" and time.monotonic()-started < 5:
            continue
        previous = validate(line, previous)
        count += 1
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", required=True, help="开发板 USB_UART 对应 COM 号")
    args = parser.parse_args()
    folder = ROOT / "logs"
    folder.mkdir(exist_ok=True)
    path = folder / datetime.now(timezone.utc).strftime("stage2-%Y%m%dT%H%M%S%fZ.log")
    print("日志", path)
    try:
        with path.open("x", encoding="utf8") as log:
            with serial.Serial(port=None, baudrate=115200, timeout=4) as port:
                port.port = args.port
                port.dtr = False
                port.rts = False
                port.open()
                port.reset_input_buffer()
                capture(port, log)
            print("PASS 100/100", file=log)
        print("PASS 100/100")
        return 0
    except (OSError, ValueError) as err:
        print("未通过", err, file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
