"""Verify stage 6 hardware evidence offline, without opening serial ports."""
import json
import sys
import unittest
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / "tools"))
from check_stage3 import Check, Stage6, report_line
from check_stage6 import analyze

base = root / "tests/evidence/stage6"


class Replay(unittest.TestCase):
    def test_poll(self):
        for case in ("T02", "T03", "T04"):
            with self.subTest(case=case):
                folder = base / case
                saved = json.loads((folder / "summary.json").read_bytes())
                stream, check = Stage6(), Check(case)
                with (folder / "board.txt").open("rb") as log:
                    for index, raw in enumerate(log):
                        line = report_line(raw.split(b" ", 1)[1], index == 0)
                        if line is None:
                            continue
                        row = stream.unwrap(line)
                        if row:
                            self.assertFalse(check.finished)
                            check.feed(row)
                self.assertTrue(check.finished)
                self.assertEqual(saved["result"], "PASS")
                self.assertEqual(stream.session, saved["session"])
                self.assertEqual(len(stream.diag), saved["diagnostics"])
                self.assertEqual(check.max_gap, saved["max_b_gap_ms"])
                self.assertEqual({str(k): v for k, v in check.summary().items()}, saved["stations"])
                if case == "T02":
                    self.assertEqual(check.rounds, {1: 1000, 2: 1000})
                    self.assertFalse(check.errors)
                    self.assertGreaterEqual(len(stream.diag), 190)
                if case == "T03":
                    self.assertEqual(check.last[1]["state"], 1)
                    self.assertGreaterEqual(check.offline_b, 3)

    def test_tap(self):
        folder = base / "T07"
        saved = json.loads((folder / "summary.json").read_bytes())
        chunks = [(float(t), bytes.fromhex(data)) for t, data in
                  (line.split() for line in (folder / "tap.txt").read_text().splitlines())]
        self.assertGreaterEqual(saved["end"]-saved["start"], 30)
        for key, value in analyze(chunks, saved["start"], saved["end"]).items():
            self.assertEqual(saved[key], value)
        stream = Stage6()
        for row in (folder / "board.txt").read_text().splitlines():
            stream.unwrap(row.split(" ", 1)[1])
        self.assertEqual(stream.session, saved["session"])
        self.assertEqual(stream.diag, saved["diagnostics"])
        self.assertGreaterEqual(len(stream.diag), 2)

    def test_resets(self):
        folder = base / "T06"
        # Cross-check SQLite successful inserts against the original stream.
        # A physical RESET can truncate a transmission right before BOOT.
        raw_saved = [r.split(" ", 1)[1] for r in
                     (folder / "reset-db.txt").read_text().splitlines()]
        sessions = {}
        accepted = []
        stream = Stage6()
        for row in (folder / "resets.txt").read_text(encoding="utf8").splitlines():
            line = row.split(" ", 1)[1]
            if line.endswith("BOOT stage4"):
                stream = Stage6()
            elif line.startswith(("S4 ", "D6 ")):
                data = stream.unwrap(line)
                if not data or " result=OK " not in data:
                    continue
                fields = dict(kv.split("=") for kv in data.split()[1:])
                sessions.setdefault(stream.session, []).append(
                    (int(fields["seq"]), int(fields["id"])))
                accepted.append(line)
        self.assertEqual(accepted, raw_saved)
        self.assertEqual(len(sessions), 11)
        for samples in list(sessions.values())[1:]:
            self.assertEqual(samples[:2], [(1, 1), (2, 2)])

    def test_serial(self):
        for mode in ("cycles", "retry"):
            with self.subTest(mode=mode):
                rows = (base/"T06"/(mode+".txt")).read_text(encoding="utf8").splitlines()
                self.assertTrue(rows[-1].endswith("PASS "+mode))
                seen = set()
                stream = Stage6()
                stations = set()
                for row in rows:
                    line = row.split(" ", 1)[1]
                    if line.startswith("BOOT "):
                        stream = Stage6()
                        stations.clear()
                    elif line.startswith(("S4 ", "D6 ")):
                        data = stream.unwrap(line)
                        if data and " result=OK " in data:
                            stations.add(int(data.split(" id=")[1].split()[0]))
                    elif line.startswith(("RESET ", "CYCLE ")):
                        self.assertEqual(stations, {1, 2})
                        self.assertEqual(line.split()[2], stream.session)
                        seen.add(stream.session)
                        stations.clear()
                self.assertEqual(len(seen), 1)
                if mode == "cycles":
                    self.assertEqual(sum(" CYCLE " in row for row in rows), 10)


if __name__ == "__main__":
    unittest.main(verbosity=2)
