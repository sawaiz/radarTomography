"""Feed the real Python host protocol into the firmware header on a fake DAC."""
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(FW))
import iqtx


class Replay(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.exe = Path(temp.name) / "iqtx"
        subprocess.run(["cc", "-std=c11", "-Wall", "-Wextra", "-Werror",
                        "-I", FW/"main/common", FW/"tests/iqtx_harness.c",
                        "-lz", "-o", cls.exe], check=True)

    def setUp(self):
        self.dev = subprocess.Popen([self.exe], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.words = [1 | (1023 << 10)] * 256

    def tearDown(self):
        self.dev.stdin.close()
        self.assertEqual(self.dev.wait(timeout=3), 0)
        self.dev.stdout.close()

    def write(self, data):
        self.dev.stdin.write(data)
        self.dev.stdin.flush()

    def readline(self):
        return self.dev.stdout.readline()

    def send(self, line):
        self.write((line+"\n").encode())
        return self.readline().decode().strip()

    def test_upload_and_disarm(self):
        iqtx.transfer(self, 40, self.words)
        self.assertEqual(self.send("IQPLAY FIXTURE "+iqtx.crc(self.words)), "ERR inactive")
        self.assertEqual(self.send("!status"), "0 0 0")

    def test_paired(self):
        import io
        import json
        import zlib
        payload = b"\x01\x00\x00\x00"*16380
        class Rx(io.BytesIO):
            def write(self, data):
                commands.append(data)
        commands = []
        replies = (b"BENCH 1 C3 RX 01:02:03:04:05:06\nCAPS ARMCAP\nOK\nOK\n"
                   b"GAIN MANUAL 30 0 0 0\nARMED\nTRIGGER 1 101 105\n")
        rx = Rx(replies + f"DATA 16380 {zlib.crc32(payload):08x} 205\n".encode() + payload)
        with tempfile.TemporaryDirectory() as folder:
            out = Path(folder)
            iqtx.transfer(self, 80, self.words, True, rx=rx, out=out)
            self.assertEqual(commands[-1], b"ARMCAP 16380 0\n")
            self.assertEqual((out/"rx.raw").read_bytes(), payload)
            meta = json.loads((out/"rx.json").read_text())
            self.assertEqual(meta["trigger"]["capture_us"], 105)
            self.assertEqual(meta["near_rail_samples"], 0)
            self.assertEqual(self.send("!edges"), "1")
            self.assertEqual(self.send("!status"), "1 256 1")

    def test_missing_arm_never_triggers(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder, patch.object(
                iqtx, "arm_receiver", side_effect=RuntimeError("RX did not arm")):
            with self.assertRaisesRegex(RuntimeError, "RX did not arm"):
                iqtx.transfer(self, 40, self.words, True, rx=object(), out=Path(folder))
        self.assertEqual(self.send("!edges"), "0")
        self.assertEqual(self.send("!status"), "0 0 0")
        self.assertEqual(self.send("IQPLAY FIXTURE "+iqtx.crc(self.words)), "ERR inactive")

    def test_once(self):
        self.assertIn("DAC_DONE 80 256", iqtx.transfer(self, 80, self.words, True))
        self.assertEqual(self.send("IQPLAY FIXTURE "+iqtx.crc(self.words)), "ERR inactive")
        with self.assertRaisesRegex(RuntimeError, "cooldown"):
            iqtx.transfer(self, 80, self.words, True)
        self.assertEqual(self.send("!status"), "1 256 1")

    def test_maximum(self):
        iqtx.transfer(self, 40, self.words*32, True)
        self.assertEqual(self.send("!status"), "1 8192 0")

    def test_bad_input(self):
        for bad in ["IQDATA 0010 "+"00000"*16, "IQDATA 0000 "+"00080"*16,
                    "IQDATA 0000 "+"000zz"*16, "IQCHECK", "IQPLAY FIXTURE 00000000"]:
            self.assertEqual(self.send("IQBEGIN 0050 0100 00000000"), "READY")
            self.assertTrue(self.send(bad).startswith("ERR"))
        for bad in ["0010 0100", "0050 0000", "0050 0101", "0050 2010"]:
            self.assertTrue(self.send("IQBEGIN "+bad+" 00000000").startswith("ERR"))
        self.assertEqual(self.send("!status"), "0 0 0")

    def test_crc_and_expiry(self):
        self.send("IQBEGIN 0050 0100 00000000")
        for i in range(16):
            self.send(f"IQDATA {16*i:04x} "+"00001"*16)
        self.assertEqual(self.send("IQCHECK"), "ERR protocol_or_crc")
        self.send("IQBEGIN 0050 0100 00000000")
        self.write(b"!expire\n")
        self.assertEqual(self.send("IQDATA 0000 "+"00001"*16), "ERR inactive")
        self.assertEqual(self.send("!status"), "0 0 0")

    def failure(self, mode, state):
        self.write(mode+b"\n")
        with self.assertRaisesRegex(RuntimeError, "ERR dac"):
            iqtx.transfer(self, 80, self.words, True)
        self.assertEqual(self.send("!status"), state)

    def test_timeout(self):
        self.failure(b"!timeout", "1 256 1")

    def test_stale(self):
        self.failure(b"!stale", "0 0 0")

    def test_corruption_after_tune(self):
        self.failure(b"!corrupt", "0 0 0")

    def test_encode(self):
        data = {"format":"MICROWAVE_IQ_1","rate_msps":80,"iq":[[1,-1]]}
        rate, words = iqtx.encode(data)
        self.assertEqual((rate, len(words), words[0]), (80, 256, 64 | (960<<10)))
        for bad in [[], [[0,0]], [[float("inf"),1]], [[0,1]]*8193]:
            with self.assertRaises(ValueError):
                iqtx.encode(dict(data, iq=bad))


if __name__ == "__main__":
    unittest.main()
