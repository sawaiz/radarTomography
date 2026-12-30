"""Convert Chirp Lab IQ to a bounded C3 fixture upload. Offline unless --port is set."""
import argparse
import json
import math
from pathlib import Path
import struct
import zlib


def encode(data, peak=64):
    if data.get("format") != "MICROWAVE_IQ_1" or data.get("rate_msps") not in (40, 80):
        raise ValueError("Expected Chirp Lab JSON at 40 or 80 MS/s")
    iq = data["iq"]
    if not isinstance(iq, list) or not 1 <= len(iq) <= 8192 or not 1 <= peak <= 127:
        raise ValueError("Use 1–8192 complex samples and peak 1–127")
    for pair in iq:
        if not isinstance(pair, list) or len(pair) != 2 or not all(
                type(x) in (float, int) and math.isfinite(x) for x in pair):
            raise ValueError("Each sample must be a finite [I,Q] pair")
    maximum = max(abs(x) for pair in iq for x in pair)
    if maximum == 0:
        raise ValueError("Reference has no signal")
    def bits(x):
        return round(x / maximum * peak) & 1023
    words = [bits(i) | bits(q) << 10 for i, q in iq]
    words += [0] * (max(256, (len(words) + 15) // 16 * 16) - len(words))
    return int(data["rate_msps"]), words


def crc(words):
    return f"{zlib.crc32(struct.pack('<%dI' % len(words), *words)):08x}"


def transfer(dev, rate, words, play=False):
    check = crc(words)
    def exchange(line, expected):
        dev.write((line + "\n").encode("ascii"))
        response = dev.readline().decode("ascii").strip()
        if response != expected:
            raise RuntimeError(f"{line.split()[0]} expected {expected}, received {response!r}")
    exchange("IQTX?", "IQTX 1 C3 2437 40,80 8192 16")
    exchange(f"IQBEGIN {rate:04x} {len(words):04x} {check}", "READY")
    for offset in range(0, len(words), 16):
        payload = "".join(f"{word:05x}" for word in words[offset:offset+16])
        exchange(f"IQDATA {offset:04x} {payload}", f"NEXT {offset+16}")
    exchange("IQCHECK", "VERIFIED " + check)
    if not play:
        exchange("IQABORT", "ABORTED")
        return "Upload verified and disarmed"
    # Never retry a play, even if the device's reply was lost.
    dev.write(f"IQPLAY FIXTURE {check}\n".encode("ascii"))
    answer = dev.readline().decode("ascii").strip()
    if not answer.startswith(f"DAC_DONE {rate} {len(words)} "):
        raise RuntimeError(f"Unconfirmed playback, do not auto-retry: {answer!r}")
    return answer + " (engine indication only, verify RF independently)"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--peak", type=int, default=64)
    parser.add_argument("--port", help="Dedicated fixture serial port. Default verifies upload only.")
    parser.add_argument("--play-once", action="store_true", help="One shielded fixture test at 2437 MHz")
    args = parser.parse_args()
    if args.play_once and not args.port:
        parser.error("--play-once requires --port")
    data = json.loads(args.reference.read_text())
    rate, words = encode(data, args.peak)
    print(f"{len(words)} words ({len(words)-len(data['iq'])} padded), requested {rate} MS/s, "
          f"{len(words)/rate:.3f} us nominal, CRC {crc(words)}")
    if args.port:
        import serial
        with serial.Serial(args.port, 2000000, timeout=3, write_timeout=3, exclusive=True) as dev:
            dev.reset_input_buffer()
            print(transfer(dev, rate, words, args.play_once))


if __name__ == "__main__":
    main()
