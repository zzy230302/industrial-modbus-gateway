"""Read NetCheck telemetry and ping only the directly connected board on Windows."""
import argparse
import ipaddress
import json
import re
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path

import serial

BOARD = "169.254.75.30"


def interface_address(index):
    command = (
        f"Get-NetIPAddress -InterfaceIndex {index} -AddressFamily IPv4 "
        "-ErrorAction SilentlyContinue | Where-Object AddressState -eq Preferred "
        "| Select-Object -ExpandProperty IPAddress"
    )
    output = subprocess.run(["powershell.exe", "-NoProfile", "-Command", command],
                            capture_output=True, timeout=12).stdout
    for item in output.splitlines():
        ip = ipaddress.IPv4Address(item.decode("ascii"))
        if ip.is_link_local and str(ip) != BOARD:
            return str(ip)
    return None


def run(port, index):
    data = {"board": BOARD, "ifindex": index, "uart": []}
    root = Path(__file__).resolve().parents[1] / "logs"
    root.mkdir(exist_ok=True)
    file = root / datetime.now(timezone.utc).strftime("netcheck-%Y%m%dT%H%M%SZ.json")
    print(file, flush=True)
    try:
        with serial.Serial(None, 115200, timeout=3) as console:
            console.port, console.dtr, console.rts = port, False, False
            console.open()
            for _ in range(6):
                text = console.read_until(b"\n", 512).decode("utf8", "replace").strip()
                data["uart"].append(text)
                print(text, flush=True)
                status = re.fullmatch(r"NETCHECK ip=169\.254\.75\.30 phy=([0-9A-F]{4}):"
                                      r"([0-9A-F]{4}) bsr=([0-9A-F]{4}) sr=([0-9A-F]{4})", text)
                if status:
                    phy1, phy2, bsr, _ = (int(v, 16) for v in status.groups())
                    if (phy1, phy2) not in ((0, 0), (65535, 65535)) and bsr != 65535 and bsr & 4:
                        break
            else:
                raise RuntimeError("未收到有效 PHY 链路状态")
        for _ in range(12):
            local = interface_address(index)
            if local:
                break
            time.sleep(2)
        if not local:
            raise RuntimeError("有线网卡未获得链路本地地址")
        data["local"] = local
        # Force the wired source address, leaving WLAN and VPN routes unchanged.
        reply = subprocess.run(["ping.exe", "-4", "-S", local, "-n", "4", "-w", "1500", BOARD],
                               capture_output=True, timeout=14)
        data["ping"] = reply.stdout.decode("gb18030", "replace")
        print(data["ping"], flush=True)
        data["received"] = sum(BOARD in line and "TTL=" in line.upper()
                               for line in data["ping"].splitlines())
        if data["received"] != 4:
            raise RuntimeError("未收到四次有效应答")
        data["result"] = "PASS"
    finally:
        file.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--board", required=True)
    parser.add_argument("--interface", type=int, required=True)
    args = parser.parse_args()
    run(args.board, args.interface)
