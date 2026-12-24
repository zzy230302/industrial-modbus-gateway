"""在仓库根目录运行。用 MSVC 生成的 C 库回放阶段 1 的真实串口数据。"""
import ctypes as ct
import json
from pathlib import Path
import unittest


class Query(ct.Structure):
    _fields_ = [("station", ct.c_uint8), ("function", ct.c_uint8),
                ("start", ct.c_uint16), ("count", ct.c_uint16)]


class Replay(unittest.TestCase):
    def test_real_frames(self):
        lib = ct.CDLL(str(Path("build/rtu.dll").resolve()))
        lib.rtu_request.argtypes = [ct.POINTER(Query), ct.c_void_p, ct.c_size_t]
        lib.rtu_parse.argtypes = [ct.POINTER(Query), ct.c_char_p, ct.c_size_t,
                                  ct.POINTER(ct.c_uint16), ct.c_size_t, ct.c_void_p]
        root = Path("tests/golden")
        rows = [json.loads(line) for line in
                (root / "pc30.jsonl").read_text(encoding="utf8").splitlines()]
        self.assertEqual([row["seq"] for row in rows], list(range(1, 31)))
        self.assertEqual(rows[-1], json.loads((root / "zhongsheng.json").read_bytes()))
        first = json.loads((root / "first.json").read_bytes())
        for row in [first, *rows]:
            with self.subTest(utc=row["utc"]):
                c = row["config"]
                q = Query(c["station"], c["function"], c["start"], c["count"])
                tx = ct.create_string_buffer(8)
                self.assertEqual(lib.rtu_request(q, tx, 8), 0)
                self.assertEqual(tx.raw, bytes.fromhex(row["tx"]))
                rx = bytes.fromhex(row["rx"])
                regs = (ct.c_uint16 * 2)()
                self.assertEqual(lib.rtu_parse(q, rx, len(rx), regs, 2, None), 0)
                self.assertEqual(list(regs), row["registers"])
                t, h = regs
                self.assertEqual((t if t < 10000 else 10000 - t) / 10, row["temp_c"])
                self.assertEqual(h / 10, row["rh_percent"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
