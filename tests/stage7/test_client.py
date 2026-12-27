"""Offline Modbus TCP client framing tests. Does not access a network."""
from io import BytesIO, StringIO
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[2]/"tools"))
from check_stage7 import request, response


class Segments(BytesIO):
    def recv(self, n):
        return self.read(min(n, 2))


class ClientTests(unittest.TestCase):
    def test_split_and_stream(self):
        sock = Segments(bytes.fromhex("000100000007010304ffec01f4 000200000003018402"))
        self.assertEqual(request(1, 0, 2).hex(), "000100000006010300000002")
        self.assertEqual(response(sock, request(1, 0, 2), StringIO()), [65516, 500])
        response(sock, request(2, 8, 1, 4), StringIO(), 2)

    def test_truncated(self):
        with self.assertRaises(ConnectionError):
            response(Segments(bytes.fromhex("000100000013010310")), request(1), StringIO())

    def test_mismatch(self):
        for packet in ("000200000003018302", "000100010003018302", "000100000003028302",
                       "000100000003018303", "0001000000ff01"):
            with self.subTest(packet=packet), self.assertRaises(ValueError):
                response(Segments(bytes.fromhex(packet)), request(1,8,1), StringIO(), 2)


if __name__ == "__main__":
    unittest.main(verbosity=2)
