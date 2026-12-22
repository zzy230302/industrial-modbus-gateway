import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

from tools.read_sensor import collect, decode, packet, request

CFG = json.loads(Path("tools/zhongsheng.json").read_text(encoding="utf8"))
FRAME = bytes.fromhex("01 04 04 28 0A 01 F4 D2 31")


class FakePort:
    def __init__(self, replies):
        self.replies = iter(replies)

    def reset_input_buffer(self):
        self.buffer = b""

    def write(self, data):
        self.buffer = next(self.replies)
        return len(data)

    def flush(self):
        pass

    @property
    def in_waiting(self):
        return len(self.buffer)

    def read(self, n):
        out, self.buffer = self.buffer[:n], self.buffer[n:]
        return out


class SensorTests(unittest.TestCase):
    def test_request(self):
        self.assertEqual(request(CFG).hex(), "01040000000271cb")

    def test_negative(self):
        self.assertEqual(decode(FRAME, CFG), dict(registers=[10250, 500],
                                                 temp_c=-25, rh_percent=50))

    def test_encoding_boundary(self):
        for raw, expected in [(250, 25), (10000, 0), (10001, -0.1)]:
            rx = packet(b"\x01\x04\x04" + raw.to_bytes(2, "big") + bytes(2))
            self.assertEqual(decode(rx, CFG)["temp_c"], expected)

    def test_invalid(self):
        for data, reason in [(b"", "超时"), (FRAME[:-1], "截断"),
                             (FRAME + b"x", "多余"), (FRAME[:-1]+b"x", "CRC"),
                             (packet(bytes.fromhex("018402")), "异常码 0x02"),
                             (packet(bytes.fromhex("01040203e8")), "数量"),
                             (packet(bytes.fromhex("02030400010002")), "站号")]:
            with self.assertRaisesRegex(ValueError, reason):
                decode(data, CFG)

    def test_config(self):
        for change in [dict(function=6), dict(station=0), dict(start=65535),
                       dict(count=126), dict(humidity_index=0), dict(temperature_divisor=0)]:
            with self.assertRaises(ValueError):
                request(CFG | change)

    def test_alternate_mapping(self):
        c = CFG | dict(function=3, humidity_index=0, temperature_index=1)
        self.assertEqual(request(c)[1], 3)
        self.assertEqual(decode(packet(bytes.fromhex("01030401f400fa")), c)["temp_c"], 25)

    @patch("tools.read_sensor.time.sleep")
    def test_capture(self, _sleep):
        for first in [FRAME, b"", FRAME[:-1], FRAME + b"x"]:
            with tempfile.TemporaryDirectory() as root, redirect_stdout(io.StringIO()):
                folder = Path(root) / "run"
                ok = collect(FakePort([first, FRAME]), CFG, 2, 0.2, 1, folder)
                self.assertEqual(ok, first == FRAME)
                self.assertEqual((folder / "candidate.json").exists(), ok)
                lines = (folder / "frames.jsonl").read_text(encoding="utf8").splitlines()
                self.assertEqual(len(lines), 2)
                self.assertEqual("error" in json.loads(lines[0]), not ok)
