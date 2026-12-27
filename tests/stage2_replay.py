"""Offline integration only: replay genuine PC frames through the board application."""
from contextlib import redirect_stdout
import io
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))
from check_stage2 import capture, validate, GOLD
from read_sensor import packet


def reports(frames):
    return subprocess.check_output(["build/stage2_host.exe", *frames], text=True).splitlines()


class FakePort:
    def __init__(self, lines):
        self.lines = iter(lines)

    def read_until(self, end, size):
        return next(self.lines, "").encode("ascii")


class Stage2(unittest.TestCase):
    def test_replay(self):
        rows = [json.loads(line) for line in Path("tests/golden/pc30.jsonl").read_bytes().splitlines()]
        rows.append(json.loads(Path("tests/golden/first.json").read_bytes()))
        frames = [r["rx"].replace(" ", "") for r in rows]
        lines = reports(frames)
        self.assertEqual(len(lines), 31)
        for i, line in enumerate(lines):
            self.assertEqual(validate(line, i), i+1)
            self.assertIn("rx="+frames[i], line)

    def test_archived_t01(self):
        lines = Path("tests/evidence/stage2/T01.txt").read_text(encoding="utf8").splitlines()
        self.assertEqual(lines.pop(), "PASS 100/100")
        self.assertEqual(len(lines), 100)
        previous = None
        for row in lines:
            _, line = row.split(" ", 1)
            previous = validate(line, previous)
        self.assertEqual(previous, 243)

    def test_bad_frames(self):
        rx = GOLD["rx"].replace(" ", "")
        lines = reports(["", rx[:-2], rx[:-2]+"00", "018402C2C1"])
        self.assertEqual(len(lines), 4)
        for line, error in zip(lines, ["TIMEOUT", "TRUNCATED", "CRC", "EXCEPTION"]):
            self.assertIn("err="+error, line)
            with self.assertRaises(ValueError):
                validate(line, None)

    def test_negative(self):
        line, = reports([packet(bytes.fromhex("010404280a01f4")).hex()])
        self.assertIn("temp_x10=-250", line)
        validate(line, None)

    def test_sequence(self):
        lines = [s+"\r\n" for s in reports([GOLD["rx"].replace(" ", "")]*100)]
        with redirect_stdout(io.StringIO()):
            self.assertEqual(capture(FakePort(lines), io.StringIO()), 100)
            for bad in [lines[0], lines[2], "BOOT stage2\r\n", "BOOT stage2 IWDG\r\n",
                        lines[1].replace("148", "149"), lines[1].replace("01040000", "01040001"),
                        lines[1].replace("7B1F", "7B1E"), ""]:
                with self.assertRaises(ValueError):
                    capture(FakePort([lines[0], bad, *lines[2:]]), io.StringIO())


if __name__ == "__main__":
    unittest.main(verbosity=2)
