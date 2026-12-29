"""Capture one IQALIGN record from the optional ESP-SDR C3 diagnostic build.

Example (C3 already tuned to 2412 MHz with manual gain):

  python capture_c3_iqalign.py /dev/cu.usbmodem... 2413250000 \
      --pilot-hz 1250000 --center-mhz 2412 --n 16380 --rate-msps 40 \
      --output results/c3_iq_align/nodeA

The device must be built with -DSAWAIZ_C3_IQALIGN=ON and must be in
GAIN MANUAL. The tool saves the raw 32-bit C3 words and verifies the CRC.
"""
import argparse
import hashlib
import json
import time
import zlib
from pathlib import Path

import numpy as np


RATE_CODES = {80: 0, 40: 1, 16: 6, 20: 2, 10: 3, 8: 4, 4: 5}


def parse_header(line):
    tokens = line.decode("ascii").strip().split()
    if len(tokens) != 12 or tokens[0] != "IQALIGN":
        raise ValueError(f"unexpected reply: {line!r}")
    return {
        "samples": int(tokens[1]),
        "rate_code": int(tokens[2]),
        "phase_rad": float(tokens[3]),
        "freq_offset_hz": float(tokens[4]),
        "phase_rms_rad": float(tokens[5]),
        "freq_stderr_hz": float(tokens[6]),
        "snr_db": float(tokens[7]),
        "clock_scale_ppm": float(tokens[8]),
        "capture_start_local_us": int(tokens[9]),
        "capture_elapsed_us": int(tokens[10]),
        "crc32": int(tokens[11], 16),
    }


def decode_words(words):
    def signed10(x):
        x = x.astype(np.int32) & 0x3FF
        return (x ^ 512) - 512

    i = signed10(words)
    q_wire = signed10(words >> 10)
    return np.column_stack((i, -q_wire)).astype(np.int16)


def read_exact(port, size):
    chunks = []
    remaining = size
    while remaining:
        chunk = port.read(remaining)
        if not chunk:
            raise TimeoutError(f"short IQALIGN payload: {size - remaining}/{size}")
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def capture(port, baud, pilot_hz, pilot_rf_hz, samples, rate_msps, prefix, setup,
            timeout=15, query_info=False):
    import serial

    raw_path = Path(str(prefix) + ".raw")
    meta_path = Path(str(prefix) + ".json")
    iq_path = Path(str(prefix) + ".iq.npy")
    rate_code = RATE_CODES[rate_msps]
    device_info = {}
    with serial.Serial(port, baud, timeout=timeout) as dev:
        if query_info:
            if hasattr(dev, "reset_input_buffer"):
                dev.reset_input_buffer()
            for info_cmd in ("VERSION?", "CAPS"):
                dev.write((info_cmd + "\n").encode())
                device_info[info_cmd.rstrip("?").lower()] = dev.readline().decode("ascii", "replace").strip()
        for command in setup:
            dev.write((command + "\n").encode())
            reply = dev.readline().strip()
            if not reply or reply.startswith(b"ERR"):
                raise RuntimeError(f"{command} failed: {reply!r}")
        dev.write(
            f"IQALIGN {samples} {rate_code} {pilot_hz} {pilot_rf_hz}\n".encode()
        )
        header_bytes = dev.readline()
        if header_bytes.startswith(b"ERR"):
            raise RuntimeError(header_bytes.decode().strip())
        header = parse_header(header_bytes)
        if header["samples"] != samples or header["rate_code"] != rate_code:
            raise ValueError(f"capture header mismatch: {header}")
        payload = read_exact(dev, samples * 4)
    words = np.frombuffer(payload, dtype="<u4")
    if zlib.crc32(payload) & 0xFFFFFFFF != header["crc32"]:
        raise ValueError("CRC mismatch")
    raw_sha256 = hashlib.sha256(payload).hexdigest()
    gain_bytes = (words >> 20) & 0xFF
    gain_changes = int(np.count_nonzero(gain_bytes != gain_bytes[0]))
    iq = decode_words(words)
    clipped_samples = int(np.count_nonzero((iq <= -512) | (iq >= 511)))
    raw_path.write_bytes(payload)
    np.save(iq_path, iq)
    record = {
        "format": "SAWAIZ_C3_IQALIGN_1",
        "host_time_unix_ns": time.time_ns(),
        "port": port,
        "command": {
            "samples": samples,
            "rate_msps": rate_msps,
            "pilot_offset_hz": pilot_hz,
            "pilot_rf_hz": pilot_rf_hz,
        },
        "setup_commands": setup,
        "header": header,
        "raw_sha256": raw_sha256,
        "gain_index": int(gain_bytes[0]),
        "gain_changes": gain_changes,
        "clipped_samples": clipped_samples,
        "raw_file": raw_path.name,
        "iq_file": iq_path.name,
        "note": (
            "capture_start_local_us is the C3's own timer at the software "
            "trigger; it is not synchronized to another device"
        ),
    }
    if device_info:
        record["device_info"] = device_info
    meta_path.write_text(json.dumps(record, indent=2) + "\n")
    return record


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("port")
    parser.add_argument("pilot_rf_hz", type=int)
    parser.add_argument("--pilot-hz", type=int, default=1250000)
    parser.add_argument("--center-mhz", type=int, default=2412)
    parser.add_argument("--n", type=int, default=16380)
    parser.add_argument("--rate-msps", type=int, choices=sorted(RATE_CODES), default=40)
    parser.add_argument("--baud", type=int, default=115200,
                        help="USB Serial/JTAG ignores this; UART0 uses 2000000 by default")
    parser.add_argument("--output", required=True)
    parser.add_argument(
        "--manual-gain", type=int, default=None,
        help="if set, send GAIN MANUAL <code> before the capture",
    )
    parser.add_argument(
        "--fixed-phase-us", type=int, default=None,
        help="if set, send CAPPHASE FIXED <us> before the capture",
    )
    parser.add_argument(
        "--set-frequency", action="store_true",
        help="if set, send FREQ <center-mhz> before the capture",
    )
    parser.add_argument(
        "--query-info", action="store_true",
        help="query VERSION? and CAPS before capture for provenance",
    )
    parser.add_argument(
        "--timeout", type=float, default=15.0,
        help="serial read timeout in seconds (default: 15)",
    )
    args = parser.parse_args()
    setup = []
    if args.set_frequency:
        setup.append(f"FREQ {args.center_mhz}")
    if args.manual_gain is not None:
        setup.append(f"GAIN MANUAL {args.manual_gain}")
    if args.fixed_phase_us is not None:
        setup.append(f"CAPPHASE FIXED {args.fixed_phase_us}")
    record = capture(
        args.port, args.baud, args.pilot_hz, args.pilot_rf_hz, args.n,
        args.rate_msps, args.output, setup,
        timeout=args.timeout, query_info=args.query_info,
    )
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    main()
