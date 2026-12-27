"""Offline evidence check. This does not open COM ports or generate samples."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from check_stage3 import Check
from slave import reply


class HardwareReplay(unittest.TestCase):
    def verify(self, case):
        folder = ROOT / "tests/evidence/stage3" / case
        saved = json.loads((folder / "summary.json").read_bytes())
        check = Check(case)
        matched = []
        for row in (folder / "board.txt").read_text(encoding="utf8").splitlines():
            _, line = row.split(" ", 1)
            self.assertFalse(check.finished)
            before = check.stage
            mode = check.mode()
            check.feed(line)
            if before != "warmup" and " id=2 " in line:
                r = check.last[2]
                matched.append((mode, r["tx"].lower(), r["rx"].lower() or "-"))
        self.assertTrue(check.finished)
        self.assertEqual(saved["case"], case)
        self.assertEqual(saved["result"], "PASS")
        self.assertEqual(saved["stations"], {str(k): v for k, v in check.summary().items()})
        self.assertEqual(saved["max_b_gap_ms"], check.max_gap)
        if case == "T02":
            self.assertFalse(check.errors)
            self.assertEqual(check.rounds, {1: 1000, 2: 1000})
        if case == "T03":
            self.assertGreaterEqual(check.offline_b, 3)
            self.assertEqual(check.last[1]["state"], 1)
        actual = []
        for row in (folder / "slave.txt").read_text(encoding="utf8").splitlines():
            _, mode, tx, rx = row.split()
            self.assertEqual(reply(bytes.fromhex(tx), mode).hex() or "-", rx)
            actual.append((mode, tx, rx))
        self.assertTrue(matched)
        self.assertEqual(actual[-len(matched):], matched)

    def test_T02(self):
        self.verify("T02")

    def test_T03(self):
        self.verify("T03")

    def test_T04(self):
        self.verify("T04")


if __name__ == "__main__":
    unittest.main(verbosity=2)
