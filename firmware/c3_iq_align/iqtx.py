"""Convert Chirp Lab IQ to a bounded C3 fixture upload. Offline unless --port is set."""
import argparse
from contextlib import ExitStack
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


def arm_receiver(rx, rate, gain):
    from three_c3 import identify, request
    from capture_c3_iqalign import RATE_CODES
    identity = identify(rx, "RX")
    if "ARMCAP" not in request(rx, "CAPS").split():
        raise RuntimeError("Receiver lacks GPIO capture support")
    for command in ("FREQ 2437", f"GAIN MANUAL {gain}"):
        if request(rx, command) != "OK":
            raise RuntimeError(f"RX setup failed for {command}")
    if request(rx, "GAIN?").split()[:3] != ["GAIN", "MANUAL", str(gain)]:
        raise RuntimeError("RX gain readback mismatch")
    if request(rx, f"ARMCAP 16380 {RATE_CODES[rate]}") != "ARMED":
        raise RuntimeError("RX did not arm")
    return identity


def read_receiver(rx, out, meta):
    from burst_wire import read_burst
    from capture_c3_iqalign import decode_words
    import numpy as np
    fields = rx.readline().split()
    if len(fields) != 4 or fields[0] != b"TRIGGER":
        raise RuntimeError(f"Missing receiver trigger {fields!r}")
    meta["trigger"] = dict(zip(("sequence", "edge_us", "capture_us"), map(int, fields[1:])))
    words, meta["wire"] = read_burst(rx, 16380, "CAP")
    iq = decode_words(words)
    meta["near_rail_samples"] = int((np.abs(iq) >= 511).any(axis=1).sum())
    meta["gain_stable"] = bool(len(np.unique((words >> 20) & 255)) == 1)
    meta["raw_file"] = "rx.raw"
    (out/"rx.raw").write_bytes(words.tobytes())
    (out/"rx.json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta


def upload(dev, rate, words):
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
    return check


def abort(dev):
    dev.write(b"IQABORT\n")
    if dev.readline().strip() != b"ABORTED":
        raise RuntimeError("Upload abort not acknowledged")


def transfer(dev, rate, words, play=False, *, rx=None, gain=30, out=None):
    check = upload(dev, rate, words)
    if not play:
        abort(dev)
        return "Upload verified and disarmed"
    action = "IQPLAY"
    if rx is not None:
        try:
            if out is None or not out.is_dir():
                raise ValueError("Missing capture directory")
            identity = arm_receiver(rx, rate, gain)
            action = "IQSYNC"
        except Exception:
            abort(dev)
            raise
    # Never retry a play, even if the device's reply was lost.
    dev.write(f"{action} FIXTURE {check}\n".encode("ascii"))
    answer = dev.readline().decode("ascii").strip()
    if not answer.startswith(f"DAC_DONE {rate} {len(words)} "):
        raise RuntimeError(f"Unconfirmed playback, do not auto-retry: {answer!r}")
    if rx is not None:
        meta = read_receiver(rx, out, dict(source="hardware_trigger", rx_id=identity,
            command=dict(rate_msps=rate, gain=gain, center_mhz=2437, samples=16380),
            tx_crc32=check, tx_words=len(words), tx_status=answer))
        return (f"{answer} · {out}/rx.raw · near rails {meta['near_rail_samples']} · "
                f"stable gain {meta['gain_stable']} · verify waveform separately")
    return answer + " (engine indication only, verify RF independently)"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reference", type=Path)
    parser.add_argument("--peak", type=int, default=64)
    parser.add_argument("--port", help="Dedicated fixture serial port. Default verifies upload only.")
    parser.add_argument("--play-once", action="store_true", help="One shielded fixture test at 2437 MHz")
    parser.add_argument("--rx-port", help="c3-rx observer wired to GPIO4 and common ground")
    parser.add_argument("--gain", type=int, default=30, help="Manual RX gain index")
    parser.add_argument("--out", type=Path, help="New directory for triggered IQ")
    args = parser.parse_args()
    if args.rx_port and (not args.play_once or not args.out or args.port == args.rx_port):
        parser.error("--rx-port requires distinct TX/RX ports, --play-once and --out")
    if args.out and not args.rx_port:
        parser.error("--out requires --rx-port")
    if args.play_once and not args.port:
        parser.error("--play-once requires --port")
    data = json.loads(args.reference.read_text())
    rate, words = encode(data, args.peak)
    print(f"{len(words)} words ({len(words)-len(data['iq'])} padded), requested {rate} MS/s, "
          f"{len(words)/rate:.3f} us nominal, CRC {crc(words)}")
    if args.port:
        import serial
        with ExitStack() as stack:
            def connect(port):
                dev = stack.enter_context(serial.Serial(port, 2000000, timeout=3,
                                                       write_timeout=3, exclusive=True))
                dev.reset_input_buffer()
                return dev
            dev = connect(args.port)
            rx = connect(args.rx_port) if args.rx_port else None
            if rx is not None:
                args.out.mkdir(parents=True, exist_ok=False)
                (args.out/"reference.json").write_text(json.dumps(data) + "\n")
                (args.out/"tx.bin").write_bytes(struct.pack("<%dI" % len(words), *words))
            print(transfer(dev, rate, words, args.play_once, rx=rx, gain=args.gain, out=args.out))


if __name__ == "__main__":
    main()
