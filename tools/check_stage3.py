"""Run T02/T03/T04 with an integrated simulated B and a read-only board port."""
import argparse
from collections import Counter
from datetime import datetime, timezone
import json
from queue import SimpleQueue
import threading
import time

import serial
from read_sensor import decode, request, packet
from slave import ROOT, open_bus, reply, serve

A = json.loads((ROOT / "tools/zhongsheng.json").read_bytes())
CONFIG = {1: A, 2: dict(A, station=2)}
FAULTS = ["crc", "ok", "crc", "crc", "short", "short",
          "exception", "exception", "timeout", "timeout", "ok"]
RESULT = dict(ok="OK", crc="CRC", short="TRUNCATED", exception="EXCEPTION", timeout="TIMEOUT")
MASK = 0xffffffff


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


class Check:
    def __init__(self, case):
        self.case = case
        self.ready = set()
        self.last = {}
        self.seq = None
        self.rounds = {1: 0, 2: 0}
        self.cost = {1: [], 2: []}
        self.errors = {}
        self.tally = {1: Counter(), 2: Counter()}
        self.plan = iter(FAULTS)
        self.last_b = None
        self.max_gap = 0
        self.stage = "warmup"
        self.index = 0
        self.offline_b = 0
        self.finished = False

    def mode(self):
        if self.stage == "inject" and self.index < len(FAULTS):
            return FAULTS[self.index]
        return "ok"

    def next_reply(self):
        # Advance on a real request, not on USB_UART delivery of the previous log.
        return next(self.plan, "ok") if self.stage == "inject" else "ok"

    def feed(self, line):
        require(line.startswith("S3 "), "检测到复位或非阶段 3 日志")
        fields = dict(item.split("=", 1) for item in line.split()[1:])
        for k in ("id", "seq", "ms", "try", "done", "state", "fail", "valid",
                  "temp", "rh", "age", "cost", "max", "errors"):
            fields[k] = int(fields[k])
        r = fields
        sid, seq = r["id"], r["seq"]
        require(sid in CONFIG and (self.seq is None or seq == (self.seq+1) & MASK),
                "站号异常或日志跳号")
        self.seq = seq
        tx, rx = bytes.fromhex(r["tx"]), bytes.fromhex(r["rx"])
        require(tx == request(CONFIG[sid]), "发送请求与配置不符")
        ok = r["result"] == "OK"
        prev = self.last.get(sid)
        if ok:
            values = decode(rx, CONFIG[sid])
            require(r["temp"]/10 == values["temp_c"] and r["rh"]/10 == values["rh_percent"],
                    "换算错误")
            require((r["state"], r["valid"], r["age"], r["fail"], r["done"]) ==
                    (1, 1, 0, 0, 1), "成功后快照或恢复错误")
            if sid == 2:
                require(rx == reply(tx, "ok"), "B 站值不符")
        if self.stage == "warmup":
            self.last[sid] = r
            if ok and r["try"] == 1:
                self.ready.add(sid)
            else:
                self.ready.discard(sid)
            if len(self.ready) == 2 and sid == 2:
                self.stage = {"T02": "normal", "T03": "disconnect", "T04": "inject"}[self.case]
                self.last_b = r["ms"]
            return

        attempt = 1 if prev["done"] else 2
        require(r["try"] == attempt and r["done"] == int(ok or attempt == 2),
                "重试次数或轮次结算错误")
        counts = self.tally[sid]
        counts["attempts"] += 1
        counts["retries"] += int(attempt > 1)
        counts["success"] += int(ok)
        counts["failed_rounds"] += int(not ok and r["done"])
        if not ok:
            reason = r["result"]
            counts[reason] += 1
            key = (sid, reason)
            if key in self.errors:
                require(r["errors"] == self.errors[key] + 1, "分类错误计数未累加")
            require(r["errors"] > 0, "分类错误计数为空")
            self.errors[key] = r["errors"]
            require(all(prev[k] == r[k] for k in ("valid", "temp", "rh")), "坏帧污染有效值")
            require(r["age"] == (prev["age"] + r["ms"] - prev["ms"]) & MASK, "数据年龄错误")
            failures = prev["fail"] + r["done"]
            state = (3 if failures >= 3 else 2) if r["done"] else prev["state"]
            require((r["fail"], r["state"]) == (failures, state), "故障状态转换错误")
        if r["done"]:
            require(0 <= r["cost"] <= r["max"], "耗时统计错误")
            self.rounds[sid] += 1
            self.cost[sid].append(r["cost"])
        self.last[sid] = r
        if self.case == "T04":
            require((r["ms"] - (prev if sid == 1 else self.last[1])["ms"]) & MASK < 2000,
                    "B 注入故障期间 A 刷新中断")
        if sid == 2 and ok:
            gap = (r["ms"] - self.last_b) & MASK
            self.max_gap = max(self.max_gap, gap)
            self.last_b = r["ms"]
            if self.case == "T03":
                require(gap < 2000, "B 刷新间隔达到 2 秒")
        if self.case == "T02":
            self.finished = min(self.rounds.values()) >= 1000
        elif self.case == "T03":
            if sid == 2:
                require(ok, "A 断电测试中 B 刷新失败")
                if self.stage == "offline":
                    self.offline_b += 1
                    if self.offline_b == 3:
                        self.stage = "restore"
                elif self.stage == "recovered":
                    self.finished = True
            elif not ok:
                require(r["result"] == "TIMEOUT" and not rx, "A 未按预期超时")
                if r["state"] == 3 and self.stage == "disconnect":
                    self.stage = "offline"
            elif self.stage == "restore":
                self.stage = "recovered"
            else:
                require(self.stage != "offline", "A 恢复过早，请等待恢复提示")
        elif sid == 1:
            require(ok, "注入期间 A 站异常")
        else:
            expected = self.mode()
            require(r["result"] == RESULT[expected] and rx == reply(tx, expected),
                    f"期望 B 站 {expected}，实际 {r['result']}")
            require(int(r["ex"], 16) == (2 if expected == "exception" else 0), "异常码错误")
            self.index += 1
            self.finished = self.index == len(FAULTS)

    def summary(self):
        return {sid: {**self.tally[sid], "rounds": len(costs), "max_ms": max(costs, default=None),
                      "mean_ms": sum(costs)/len(costs) if costs else None}
                for sid, costs in self.cost.items()}


def report_line(raw, first):
    require(raw.endswith(b"\n"), "串口超时或超长行")
    # Opening a live UART may start mid-report. Keep it in the raw log.
    if first and not raw.startswith((b"S3 ", b"S4 ", b"D6 ", b"BOOT", b"CONFIG")):
        return None
    return raw.decode("ascii").strip()


class Stage6:
    def __init__(self):
        self.session = None
        self.diag = []

    def unwrap(self, line):
        body, _, check = line.rpartition("*")
        require(body and packet(body.encode("ascii"))[-2:][::-1].hex().upper() == check,
                "上报 CRC 错误或板端重启")
        if body.startswith("D6 "):
            stats = dict((k, int(v)) for k, v in (f.split("=") for f in body.split()[1:]))
            require(all(stats[k] > 0 for k in ("stack_acq", "stack_tx", "stack_wd"))
                    and 1 <= stats["peak"] <= 8 and not stats["drop"] and not stats["txerr"],
                    "任务栈或上报队列异常")
            self.diag.append(stats)
            return None
        kind, session, fields = body.split(" ", 2)
        require(kind == "S4" and len(session) == 16 and self.session in (None, session),
                "非 S4 或会话改变")
        self.session = session
        return "S3 " + fields


def run(case, board, bus, output, stage6=False):
    stream = Stage6() if stage6 else None
    test = Check(case)
    stop = threading.Event()
    errors = SimpleQueue()
    folder = ROOT / "logs" / datetime.now(timezone.utc).strftime(case+"-%Y%m%dT%H%M%S%fZ")
    folder.mkdir(parents=True)
    print("原始记录目录", folder, flush=True)
    with open_bus(bus) as slave, serial.Serial(None, 115200, timeout=4) as console, \
            (folder/"board.txt").open("x", encoding="utf8") as log, \
            (folder/"slave.txt").open("x", encoding="utf8") as sim:
        console.port, console.dtr, console.rts = board, False, False
        console.open()
        console.reset_input_buffer()

        def worker():
            try:
                serve(slave, test.next_reply, sim, stop.is_set)
            except Exception as exc:
                errors.put(exc)

        thread = threading.Thread(target=worker)
        thread.start()
        first = True
        start = time.monotonic()
        try:
            while not test.finished:
                if not errors.empty():
                    raise errors.get()
                limit = 15 if test.stage == "warmup" else {"T02": 1300, "T03": 600, "T04": 35}[case]
                require(time.monotonic()-start < limit, "测试超时，请检查接线和端口")
                raw = console.read_until(b"\n", 1024)
                print(datetime.now(timezone.utc).isoformat(), raw.decode("ascii", "replace").strip(),
                      file=log, flush=True)
                line = report_line(raw, first)
                first = False
                if line is None or (test.seq is None and line == "BOOT stage3"):
                    continue
                if stream:
                    if line == "BOOT stage4" and test.seq is None:
                        continue
                    line = stream.unwrap(line)
                    if line is None:
                        continue
                before = test.stage
                test.feed(line)
                if before != test.stage:
                    output({"disconnect": "现在仅断开变送器 A 的独立电源，保持 B 连接。",
                            "restore": "现在恢复 A 的独立电源，不要复位开发板。"
                            }.get(test.stage, test.stage))
                if case != "T02" or test.seq % 100 == 0:
                    output(line)
        finally:
            stop.set()
            thread.join()
        if not errors.empty():
            raise errors.get()
    summary = {"case": case, "board": board, "bus": bus, "stations": test.summary(), "max_b_gap_ms": test.max_gap,
               "result": "REVIEW" if case == "T02" and test.errors else "PASS"}
    if stream:
        summary.update(session=stream.session, diagnostics=len(stream.diag))
        if case == "T02":
            require(len(stream.diag) >= 190, "阶段 6 诊断帧不足")
    (folder/"summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    output(summary)
    return summary["result"] == "PASS"


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("case", choices=["T02", "T03", "T04"])
    ap.add_argument("--board", required=True, help="板载 USB_UART")
    ap.add_argument("--bus", required=True, help="外置 USB 转 RS485，模拟从站 B")
    ap.add_argument("--stage6", action="store_true")
    a = ap.parse_args()
    if a.bus.upper() == a.board.upper():
        ap.error("必须指定两个不同的端口")
    try:
        passed = run(a.case, a.board, a.bus, lambda s: print(s, flush=True), a.stage6)
    except (OSError, ValueError, KeyError) as error:
        ap.exit(1, f"未通过 {error}\n")
    raise SystemExit(0 if passed else 1)
