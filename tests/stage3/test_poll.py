"""Simulated time and ports. Never use these runs as hardware evidence."""
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from check_stage3 import Check, A, FAULTS, CONFIG, report_line
from read_sensor import packet, request
from slave import reply, serve

PC_SAMPLE = bytes.fromhex(json.loads(Path("tests/golden/zhongsheng.json").read_bytes())["rx"])


class Polling(unittest.TestCase):
    def exercise(self, case):
        check = Check(case)
        seen = []
        with subprocess.Popen(["build/stage3_host.exe"], stdin=subprocess.PIPE,
                              stdout=subprocess.PIPE, text=True) as proc:
            try:
                for _ in range(2050):
                    line = proc.stdout.readline().strip()
                    self.assertTrue(line.startswith("TX "), line)
                    tx = bytes.fromhex(line[3:])
                    if tx[0] == 1:
                        data = b"" if check.stage in ("disconnect", "offline") else PC_SAMPLE
                    else:
                        mode = check.next_reply()
                        if check.stage == "inject":
                            seen.append(mode)
                        data = reply(tx, mode)
                    proc.stdin.write(data.hex()+"\n")
                    proc.stdin.flush()
                    check.feed(proc.stdout.readline().strip())
                    if check.finished:
                        break
                self.assertTrue(check.finished)
            finally:
                proc.stdin.close()
                proc.wait(timeout=3)
        self.assertEqual(proc.returncode, 0)
        if case != "T04":
            self.assertEqual(check.max_gap, 1000)
        if case == "T02":
            self.assertEqual(check.rounds, {1: 1000, 2: 1000})
            self.assertFalse(check.errors)
            self.assertEqual(check.summary()[1]["success"], 1000)
            self.assertEqual(check.summary()[2]["success"], 1000)
        if case == "T04":
            self.assertEqual(seen, FAULTS)
            self.assertEqual(check.tally[2]["retries"], 5)
            self.assertEqual(check.tally[2]["failed_rounds"], 4)
            self.assertEqual(check.last[2]["state"], 1)
            self.assertEqual(check.last[2]["age"], 0)
            self.assertGreater(check.max_gap, 4000)
            self.assertEqual(check.errors[(2, "CRC")], 3)
            for error in ("TRUNCATED", "EXCEPTION", "TIMEOUT"):
                self.assertEqual(check.errors[(2, error)], 2)
        if case == "T03":
            self.assertGreaterEqual(check.offline_b, 3)
            self.assertEqual(check.last[1]["fail"], 0)

    def test_normal(self):
        self.exercise("T02")

    def test_disconnect(self):
        self.exercise("T03")

    def test_corrupt(self):
        self.exercise("T04")

    def test_bad_evidence(self):
        def sample(station, seq, ms):
            q = request(CONFIG[station])
            rx = PC_SAMPLE if station == 1 else reply(q, "ok")
            t, h = (148, 565) if station == 1 else (235, 550)
            return (f"S3 seq={seq} ms={ms} id={station} try=1 done=1 result=OK ex=00 "
                    f"state=1 fail=0 valid=1 temp={t} rh={h} age=0 cost=30 max=30 "
                    f"errors=0 tx={q.hex()} rx={rx.hex()}")

        for bad in ["BOOT stage3", sample(1, 4, 1000), sample(2, 3, 2500),
                    sample(2, 3, 1500).replace("temp=235","temp=999"),
                    sample(1, 3, 1000).replace("state=1", "state=3")]:
            c = Check("T03")
            c.feed(sample(1, 1, 0))
            c.feed(sample(2, 2, 500))
            with self.assertRaises(ValueError):
                c.feed(bad)

    def test_mid_line_open(self):
        tail = b"\xffvalid=0 rx=\r\n"
        self.assertIsNone(report_line(tail, True))
        with self.assertRaises(ValueError):
            report_line(tail, False)
        with self.assertRaises(ValueError):
            report_line(b"", True)
        self.assertEqual(report_line(b"BOOT stage3 IWDG\r\n", True), "BOOT stage3 IWDG")
        self.assertEqual(report_line(b"S3 seq=1\r\n", True), "S3 seq=1")

    def test_filter(self):
        tx = request(CONFIG[2])
        self.assertIsNone(reply(request(A), "ok"))
        self.assertIsNone(reply(tx[:-1]+bytes([tx[-1]^1]), "ok"))
        self.assertIsNone(reply(packet(bytes.fromhex("020600000002")), "ok"))
        self.assertIsNone(reply(packet(bytes.fromhex("020400010002")), "ok"))
        q = packet(bytes.fromhex("020300000002"))
        self.assertEqual(reply(q, "ok", temp=-250), packet(bytes.fromhex("020304280a0226")))

    def test_stream(self):
        tx = request(CONFIG[2])

        class Port:
            chunks = [request(A)+PC_SAMPLE+tx[:3], tx[3:]+tx]
            written = []
            in_waiting = 1

            def read(self, count):
                return self.chunks.pop(0)

            def write(self, data):
                self.written.append(data)
                return len(data)

            def flush(self):
                pass

        port = Port()
        serve(port, lambda: "ok", io.StringIO(), lambda: not port.chunks)
        self.assertEqual(port.written, [reply(tx,"ok")]*2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
