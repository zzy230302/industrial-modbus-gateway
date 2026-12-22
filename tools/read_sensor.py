"""中盛温湿度变送器只读采集。配置依据见 docs/hardware.md。"""
import argparse
import json
import struct
import time
from datetime import datetime, timezone
from pathlib import Path

import serial


def packet(body):
    crc = 0xffff
    for byte in body:
        crc ^= byte
        for _ in range(8):
            crc = (crc >> 1) ^ (0xa001 if crc & 1 else 0)
    return body + struct.pack("<H", crc)


def request(c):
    limits = {"station": (1, 247), "start": (0, 65535), "count": (2, 125),
              "baud": (1, 115200), "function": (3, 4), "stopbits": (1, 2),
              "temperature_divisor": (1, 65535), "humidity_divisor": (1, 65535),
              "negative_base": (1, 65535)}
    for key, (low, high) in limits.items():
        if type(c[key]) is not int or not low <= c[key] <= high:
            raise ValueError(f"配置错误 {key}")
    if c["parity"] not in ("N", "E", "O") or c["start"] + c["count"] > 65536:
        raise ValueError("校验方式或寄存器范围错误")
    t, h = c["temperature_index"], c["humidity_index"]
    if t == h or any(type(i) is not int or not 0 <= i < c["count"] for i in (t, h)):
        raise ValueError("温湿度索引错误")
    return packet(struct.pack(">BBHH", c["station"], c["function"], c["start"], c["count"]))


def decode(rx, c):
    if not rx:
        raise ValueError("超时")
    if len(rx) < 5:
        raise ValueError("截断")
    fault = rx[1] & 0x80
    size = 5 if fault else 5 + rx[2]
    if len(rx) != size:
        raise ValueError("截断" if len(rx) < size else "多余字节")
    if packet(rx[:-2]) != rx:
        raise ValueError("CRC 错误")
    if rx[0] != c["station"] or (rx[1] & 127) != c["function"]:
        raise ValueError("站号或功能码不符")
    if fault:
        raise ValueError(f"异常码 0x{rx[2]:02X}")
    if rx[2] != 2 * c["count"]:
        raise ValueError("寄存器数量不符")
    regs = list(struct.unpack(f">{c['count']}H", rx[3:-2]))
    t = regs[c["temperature_index"]]
    if t >= c["negative_base"]:
        t = c["negative_base"] - t
    return {"registers": regs, "temp_c": t / c["temperature_divisor"],
            "rh_percent": regs[c["humidity_index"]] / c["humidity_divisor"]}


def exchange(port, tx, gap, timeout):
    time.sleep(gap)
    port.reset_input_buffer()
    if port.write(tx) != len(tx):
        raise OSError("请求发送不完整")
    port.flush()
    deadline = time.monotonic() + timeout
    rx = bytearray()
    # USB 可能分批交付数据，按长度拼接，收满后再检查静默期。
    while len(rx) < 256:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        port.timeout = remaining
        part = port.read(1)
        if not part:
            break
        rx.extend(part)
        if len(rx) >= 3 and len(rx) >= (5 if rx[1] & 128 else 5 + rx[2]):
            time.sleep(gap)
            rx.extend(port.read(min(257 - len(rx), port.in_waiting)))
            break
    return bytes(rx)


def collect(port, c, samples, timeout, interval, folder):
    tx = request(c)
    bits = 9 + c["stopbits"] + (c["parity"] != "N")
    gap = 3.5 * bits / c["baud"] if c["baud"] <= 19200 else 0.00175
    folder.mkdir(parents=True, exist_ok=False)
    print(f"日志目录 {folder}", flush=True)
    good = 0
    with (folder / "frames.jsonl").open("w", encoding="utf8") as log:
        for seq in range(1, samples + 1):
            start = time.monotonic()
            print(f"[{seq}/{samples}] TX {tx.hex(' ').upper()}", flush=True)
            row = {"seq": seq, "config": c, "tx": tx.hex(" ").upper()}
            try:
                rx = exchange(port, tx, gap, timeout)
                row["rx"] = rx.hex(" ").upper()
                print("RX", row["rx"] or "空")
                row.update(decode(rx, c))
                print(f"{row['temp_c']} °C  {row['rh_percent']} %RH", flush=True)
                good += 1
            except (ValueError, OSError) as err:
                row["error"] = str(err)
                print("失败", err, flush=True)
            row["utc"] = datetime.now(timezone.utc).isoformat()
            print(json.dumps(row, ensure_ascii=False), file=log, flush=True)
            if "rx" not in row:
                break
            if seq < samples:
                time.sleep(max(0, interval - (time.monotonic() - start)))
    print(f"成功 {good} / 已尝试 {seq} / 计划 {samples}")
    if good == samples:
        (folder / "candidate.json").write_text(
            json.dumps(row, indent=2, ensure_ascii=False) + "\n", encoding="utf8")
    return good == samples


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--port", required=True, help="设备管理器中转换器的 COM 号")
    ap.add_argument("--config", type=Path, default=Path(__file__).with_name("zhongsheng.json"))
    ap.add_argument("--samples", type=int, default=1, help="读取次数")
    ap.add_argument("--timeout-ms", type=int, default=200, help="单次响应超时")
    ap.add_argument("--interval-ms", type=int, default=1000, help="两次请求间隔")
    args = ap.parse_args()
    if min(args.samples, args.timeout_ms, args.interval_ms) < 1:
        ap.error("次数、超时与间隔必须为正整数")
    try:
        config = json.loads(args.config.read_text(encoding="utf-8-sig"))
        request(config)
        timeout = args.timeout_ms / 1000
        folder = Path("logs") / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
        with serial.Serial(args.port, config["baud"], parity=config["parity"],
                           stopbits=config["stopbits"], write_timeout=timeout) as port:
            return 0 if collect(port, config, args.samples, timeout,
                                args.interval_ms / 1000, folder) else 1
    except (OSError, ValueError, KeyError, TypeError, OverflowError) as err:
        ap.error(str(err))


if __name__ == "__main__":
    raise SystemExit(main())
