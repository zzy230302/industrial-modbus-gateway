"""Software-only checks. Re-sign archived S3 data as synthetic S4 for replay."""
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "tools"))
from check_stage3 import Check, Stage6, packet, request, CONFIG
from check_stage6 import analyze


def signed(body):
    return body + "*" + packet(body.encode())[-2:][::-1].hex().upper()


class Tests(unittest.TestCase):
    def test_diagnostics(self):
        stream = Stage6()
        body = "D6 ms=5000 stack_acq=1 stack_tx=2 stack_wd=3 peak=8 drop=0 txerr=0"
        self.assertIsNone(stream.unwrap(signed(body)))
        for bad in ("peak=9", "drop=1", "txerr=1", "stack_acq=0"):
            with self.assertRaises(ValueError):
                stream.unwrap(signed(body+" "+bad))
        with self.assertRaises(ValueError):
            stream.unwrap(signed(body).replace("5000", "5001"))

    def test_reset(self):
        stream = Stage6()
        stream.unwrap(signed("S4 0123456789ABCDEF seq=1"))
        with self.assertRaises(ValueError):
            stream.unwrap(signed("S4 1123456789ABCDEF seq=2"))

    def test_replay(self):
        for case in ("T02", "T03", "T04"):
            with self.subTest(case=case):
                stream = Stage6()
                test = Check(case)
                for row in (root/"tests/evidence/stage3"/case/"board.txt").read_text().splitlines():
                    line = row.split(" ", 1)[1]
                    if not line.startswith("S3 "):
                        continue
                    test.feed(stream.unwrap(signed("S4 0123456789ABCDEF "+line[3:])))
                self.assertTrue(test.finished)

    def test_tap(self):
        a = request(CONFIG[1]) + packet(bytes.fromhex("01040400B301A9"))
        b = request(CONFIG[2])
        chunks = [(t+dt, data) for t in range(30)
                  for dt, data in [(0.1, a[:5]), (0.12, a[5:]), (0.6, b)]]
        self.assertEqual(analyze(chunks, 0, 30)["A"]["count"], 30)
        with self.assertRaises(ValueError):
            analyze(chunks[:9]+chunks[12:], 0, 30)
        chunks[1] = (0.12, a[5:8] + bytes(9))
        with self.assertRaises(ValueError):
            analyze(chunks, 0, 30)


if __name__ == "__main__":
    unittest.main(verbosity=2)
