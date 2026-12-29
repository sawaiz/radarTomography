"""Plug-and-play USB capture + render bench tool for up to 3 ESP32-C3 boards.

Supports:
  1. --list-ports       Show detected USB serial ports on this Mac/Linux host
  2. --demo             Generate 3 realistic synthetic C3 captures (nodeA/B/C)
                        and render the dashboard immediately (works before boards arrive)
  3. --mode iqalign     Pull calibrated IQALIGN raw captures from 1-3 boards
                        over USB, verify CRC32 + SHA-256, and auto-render dashboard
  4. --mode cap20       Pull raw bursts with upstream CAP20 (no CW pilot needed)
                        for day-1 noise floor, DC offset and spectrum checks. CAP retains gain bits.
                        Pass --raw-cmd to override if upstream syntax differs.
  5. --mode txrx        3-board TX->RX->TX bench mode (shielded fixture ONLY):
                        triggers Board A with guarded TXRX ... FIXTURE while
                        Boards B (observer) and C (reference) capture raw I/Q.

  6. --mode trigger     Receive a common broadband event on 2-3 C3 boards.

Examples:
  # List USB ports once the 3 boards are plugged in:
  .venv/bin/python firmware/c3_iq_align/pull_c3_bench.py --list-ports

  # Test the entire save -> analyze -> render pipeline right now:
  .venv/bin/python firmware/c3_iq_align/pull_c3_bench.py --demo

  # Pull from all 3 auto-detected C3 boards with a 2413.25 MHz CW pilot:
  .venv/bin/python firmware/c3_iq_align/pull_c3_bench.py \
      --mode iqalign --pilot-rf-hz 2413250000 --pilot-hz 1250000 \
      --center-mhz 2412 --rate-msps 40 --manual-gain 42 --fixed-phase-us 0 --set-frequency
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import time
from datetime import datetime
from pathlib import Path

import numpy as np

import capture_c3_iqalign as cap_mod
from burst_wire import read_burst
import render_c3_captures as render_mod

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_OUT_ROOT = ROOT / "results" / "c3_bench"
NODE_LABELS = ["nodeA", "nodeB", "nodeC", "nodeD"]


def discover_c3_ports() -> list[str]:
    try:
        from serial.tools import list_ports
        found = []
        for p in sorted(list_ports.comports(), key=lambda x: x.device):
            dev = p.device
            if any(k in dev for k in ("usbmodem", "usbserial", "ttyACM", "ttyUSB")):
                found.append(dev)
        return found
    except Exception:
        return []


def list_ports_cli() -> None:
    try:
        from serial.tools import list_ports
        ports = list(list_ports.comports())
        if not ports:
            print("No serial ports detected.")
            return
        for p in sorted(ports, key=lambda x: x.device):
            print(f"{p.device}\t{p.description}\t{p.hwid}")
    except Exception as exc:
        print(f"Could not enumerate ports: {exc}")


def _encode_c3_words(z: np.ndarray, gain: int = 37) -> np.ndarray:
    i = np.clip(np.rint(np.real(z)), -512, 511).astype(np.int64)
    q = np.clip(np.rint(np.imag(z)), -512, 511).astype(np.int64)
    return (
        (i.astype(np.uint32) & 0x3FF)
        | (((-q).astype(np.uint32) & 0x3FF) << 10)
        | ((gain & 0xFF) << 20)
    )


def write_txrx_observer(out_dir: Path, jump_deg: float = 37.0,
                        rate_msps: int = 40, samples: int = 16380,
                        dwell_us: float = 80.0, df_hz: float = 18000.0) -> dict:
    """Plant a known carrier-phase jump in one observer burst and measure it with the C estimator."""
    out_dir.mkdir(parents=True, exist_ok=True)
    fs = rate_msps * 1e6
    f_nom = 1.25e6
    f_rf = 2.41325e9
    gap = int(round(dwell_us * 1e-6 * fs))
    gap_start = (samples - gap) // 2
    gap_end = gap_start + gap
    idx = np.arange(samples)
    t = idx / fs
    rng = np.random.default_rng(7)
    noise_i = 1.8 * rng.normal(size=samples)
    noise_q = 1.8 * rng.normal(size=samples)
    phase = 2.0 * math.pi * (f_nom + df_hz) * t + 0.35
    phase = np.where(idx >= gap_end, phase + math.radians(jump_deg), phase)
    tone = (idx < gap_start) | (idx >= gap_end)
    i_sig = noise_i + np.where(tone, 180.0 * np.cos(phase), 0.0)
    q_sig = noise_q + np.where(tone, 180.0 * np.sin(phase), 0.0)
    words = _encode_c3_words(i_sig + 1j * q_sig, gain=41)
    raw_path = out_dir / "txrx_observer.raw"
    raw_path.write_bytes(words.astype("<u4").tobytes())

    measured = estimate_jump(raw_path, fs, f_nom, f_rf)
    err = None
    if measured.get("delta_phase_deg") is not None:
        err = abs((measured["delta_phase_deg"] - jump_deg + 180.0) % 360.0 - 180.0)
    record = {
        "format": "SAWAIZ_C3_TXRX_1",
        "source": "demo_synthetic",
        "planted_jump_deg": jump_deg,
        "planted_df_hz": df_hz,
        "dwell_us": dwell_us,
        "phase_error_deg": None if err is None else round(err, 4),
        "raw_file": raw_path.name,
        **measured,
    }
    (out_dir / "txrx_observer.json").write_text(json.dumps(record, indent=2) + "\n")
    return record


def generate_demo_session(out_dir: Path, rate_msps: int = 40, samples: int = 16380) -> Path:
    """Create 3 synthetic C3 captures mimicking independent crystals, DC, and I/Q imbalance."""
    out_dir.mkdir(parents=True, exist_ok=True)
    fs_nom = rate_msps * 1e6
    lo_nom = 2.412e9
    pilot_off = 1.25e6
    pilot_rf = lo_nom + pilot_off
    rng = np.random.default_rng(20261229)

    specs = [
        ("nodeA", +14.5, 0.42, (4.5, -3.2), 1.03, 2.2, 37),
        ("nodeB", -18.2, -1.75, (-6.1, 2.8), 0.97, -3.1, 37),
        ("nodeC", +4.8, 2.31, (2.3, 5.4), 1.05, 1.8, 37),
    ]
    for label, ppm, ph0, (dc_i, dc_q), iq_amp, iq_deg, gain in specs:
        eps = ppm * 1e-6
        t = np.arange(samples) / (fs_nom * (1.0 + eps))
        # Shared pilot shifted by crystal error on both LO and ADC clock
        pilot = 135.0 * np.exp(1j * (2.0 * math.pi * (pilot_off - eps * lo_nom) * t + ph0))
        # Weak background tones + noise
        bg = (
            14.0 * np.exp(1j * (2.0 * math.pi * (-0.8e6) * t + rng.uniform(-math.pi, math.pi)))
            + 9.0 * np.exp(1j * (2.0 * math.pi * (+2.9e6) * t + rng.uniform(-math.pi, math.pi)))
        )
        noise = 2.4 * (rng.normal(size=samples) + 1j * rng.normal(size=samples)) / math.sqrt(2.0)
        z = pilot + bg + noise
        # Apply realistic front-end I/Q amplitude/phase imbalance + DC offset
        i_sig = iq_amp * np.real(z) + dc_i
        phi = math.radians(iq_deg)
        q_sig = np.imag(z) * math.cos(phi) + np.real(z) * math.sin(phi) + dc_q
        words = _encode_c3_words(i_sig + 1j * q_sig, gain=gain)
        payload = words.astype("<u4").tobytes()
        raw_path = out_dir / f"{label}.raw"
        iq_path = out_dir / f"{label}.iq.npy"
        raw_path.write_bytes(payload)
        np.save(iq_path, cap_mod.decode_words(words))
        meta = {
            "format": "SAWAIZ_C3_DEMO_1",
            "source": "demo_synthetic",
            "host_time_unix_ns": time.time_ns(),
            "port": f"DEMO:{label}",
            "command": {
                "samples": samples,
                "rate_msps": rate_msps,
                "pilot_offset_hz": pilot_off,
                "pilot_rf_hz": pilot_rf,
            },
            "raw_sha256": hashlib.sha256(payload).hexdigest(),
            "gain_index": gain,
            "raw_file": raw_path.name,
            "iq_file": iq_path.name,
            "demo_truth": {
                "clock_ppm": ppm,
                "phase0_rad": ph0,
                "dc_iq": [dc_i, dc_q],
                "iq_amp_ratio": iq_amp,
                "iq_phase_err_deg": iq_deg,
            },
        }
        (out_dir / f"{label}.json").write_text(json.dumps(meta, indent=2) + "\n")
    return out_dir


def dwell_quality(iq):
    # Switching into RX must produce live samples. This gate cannot by itself
    # verify reception of a specific external signal.
    spread = iq.std(axis=0)
    clipped = int(np.count_nonzero(np.max(np.abs(iq),axis=1)>=511))
    return dict(iq_sd=spread.tolist(),clipped=clipped,ok=bool(np.all(spread>0) and not clipped))


def estimate_jump(raw_path, fs, f_nom, f_rf):
    import subprocess, tempfile
    common = Path(__file__).resolve().parent / "main" / "common"
    cli = Path(__file__).resolve().parent / "tools" / "txrx_cli.c"
    measured = {"ok": False, "status": "uncompiled"}
    with tempfile.TemporaryDirectory() as tmp:
        binary = Path(tmp) / "txrx_cli"
        proc = subprocess.run(
            ["cc", "-std=c11", "-O2", "-Wall", "-Wextra", "-Werror",
             "-I" + str(common), str(common / "sawaiz_iq_align.c"),
             str(common / "sawaiz_txrx_timing.c"), str(cli), "-lm", "-o", str(binary)],
            capture_output=True, text=True,
        )
        if proc.returncode == 0:
            run = subprocess.run(
                [str(binary), str(fs), str(f_nom), str(f_rf), str(raw_path)],
                capture_output=True, text=True,
            )
            if run.stdout.strip():
                measured = json.loads(run.stdout)

    return measured


def pull_cap20(port: str, baud: int, samples: int, rate_msps: int, prefix: Path,
               setup: list[str], raw_cmd_template: str, timeout: float = 15.0, armed=None) -> dict:
    """Verify framed data, storing unpacked words for the existing viewer."""
    import serial

    rate_code = cap_mod.RATE_CODES[rate_msps]
    cmd_str = raw_cmd_template.format(n=samples, rate=rate_code)
    info = {}
    with serial.Serial(port, baud, timeout=timeout) as dev:
        if hasattr(dev, "reset_input_buffer"):
            dev.reset_input_buffer()
        for info_cmd in ("VERSION?", "CAPS"):
            dev.write((info_cmd + "\n").encode())
            info[info_cmd.rstrip("?").lower()] = dev.readline().decode("ascii", "replace").strip()
        for sc in setup:
            dev.write((sc + "\n").encode())
            rep = dev.readline().strip()
            if not rep or rep.startswith(b"ERR"):
                raise RuntimeError(f"{sc} failed on {port}: {rep!r}")
        dev.write((cmd_str + "\n").encode())
        trigger = {}
        if armed is not None:
            if dev.readline().strip() != b'ARMED':
                raise RuntimeError("Observer failed to arm")
            armed.set()
            line = dev.readline().split()
            if len(line) != 4 or line[0] != b'TRIGGER':
                raise RuntimeError(f"Missing trigger: {line!r}")
            trigger = dict(zip(("sequence", "edge_us", "capture_us"), map(int, line[1:])))
        words, wire = read_burst(dev, samples, "CAP" if armed else cmd_str.split()[0])
    payload = words.tobytes()
    raw_path = Path(str(prefix) + ".raw")
    iq_path = Path(str(prefix) + ".iq.npy")
    raw_path.write_bytes(payload)
    iq = cap_mod.decode_words(words)
    np.save(iq_path, iq)
    meta = {
        "format": "SAWAIZ_C3_CAP20_1",
        "source": "hardware_trigger" if armed else "hardware_cap20",
        "wire": wire, "trigger": trigger,
        "host_time_unix_ns": time.time_ns(),
        "port": port,
        "device_info": info,
        "command": {
            "samples": samples,
            "rate_msps": rate_msps,
            "raw_cmd": cmd_str,
            "pilot_offset_hz": None,
            "pilot_rf_hz": None,
        },
        "setup_commands": setup,
        "raw_sha256": hashlib.sha256(payload).hexdigest(),
        "gain_index": int((words[0] >> 20) & 0xFF) if wire["wire_bits"] == 32 else None,
        "raw_file": raw_path.name,
        "iq_file": iq_path.name,
    }
    Path(str(prefix) + ".json").write_text(json.dumps(meta, indent=2) + "\n")
    return meta


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--list-ports", action="store_true", help="list detected serial ports and exit")
    p.add_argument("--demo", action="store_true", help="generate 3 synthetic C3 captures and render")
    p.add_argument("--mode", choices=("iqalign", "cap20", "txrx", "trigger"), default="iqalign")
    p.add_argument("--fixture-confirmed", action="store_true",
                   help="required safety flag for --mode txrx (terminated shielded fixture only)")
    p.add_argument("--lead-us", type=int, default=100, help="trigger lead before first TX")
    p.add_argument("--tx-mhz", type=int, default=2412)
    p.add_argument("--dwell-us", type=int, default=100, help="TX->RX->TX dwell duration in us")
    p.add_argument("--tx-backoff-qdb", type=int, default=120, help="TX backoff in quarter-dB units (40-200)")
    p.add_argument("--ports", nargs="+", default=None, help="explicit serial ports (default: auto-detect)")
    p.add_argument("--pilot-rf-hz", type=int, default=2413250000)
    p.add_argument("--pilot-hz", type=int, default=1250000)
    p.add_argument("--center-mhz", type=int, default=2412)
    p.add_argument("--n", type=int, default=16380)
    p.add_argument("--rate-msps", type=int, choices=sorted(cap_mod.RATE_CODES), default=40)
    p.add_argument("--baud", type=int, default=2000000, help="ignored on USB Serial/JTAG; 2000000 for UART0")
    p.add_argument("--manual-gain", type=int, default=None)
    p.add_argument("--fixed-phase-us", type=int, default=None)
    p.add_argument("--set-frequency", action="store_true")
    p.add_argument("--raw-cmd", default="CAP20 {n} {rate}", help="raw command template for --mode cap20")
    p.add_argument("--bracket", type=int, nargs=4, metavar=("FIRST","PROBE","LAST","LENGTH"))
    p.add_argument("--cfo-limit", type=float, default=0, help="direct IQ CFO search half-span in Hz")
    p.add_argument("--repeat", type=int, default=1, help="number of sequential capture rounds")
    p.add_argument("--output-dir", type=Path, default=None)
    args = p.parse_args()

    if args.bracket and args.mode != "trigger":
        raise SystemExit("--bracket requires --mode trigger")
    if not 1 <= args.repeat <= 1000:
        raise SystemExit("--repeat must be 1..1000")
    if args.list_ports:
        list_ports_cli()
        return

    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    out_dir = args.output_dir or (DEFAULT_OUT_ROOT / f"{'demo' if args.demo else args.mode}_{stamp}")

    if args.demo:
        generate_demo_session(out_dir, rate_msps=args.rate_msps, samples=args.n)
        txrx = write_txrx_observer(out_dir, rate_msps=args.rate_msps, samples=args.n)
        report = render_mod.render([out_dir], export_viewers=True)
        print(f"Demo session rendered -> {out_dir / 'dashboard.png'}")
        print(f"Desktop viewer -> {ROOT / 'apps/c3_desktop/index.html'}")
        print(f"Vision Pro viewer -> {ROOT / 'apps/c3_vision/index.html'}")
        print(json.dumps({
            "acceptance_pass": report.get("acceptance_pass"),
            "pairwise": report["pairwise"],
            "txrx_phase_error_deg": txrx.get("phase_error_deg"),
            "txrx_equiv_time_ps": txrx.get("equiv_time_ps"),
        }, indent=2))
        return

    ports = args.ports or discover_c3_ports()
    if not ports:
        raise SystemExit(
            "No C3 USB serial ports found. Plug in the boards and check with --list-ports, "
            "or pass --demo to test the pipeline without hardware."
        )
    out_dir.mkdir(parents=True, exist_ok=True)
    setup = []
    if args.set_frequency:
        setup.append(f"FREQ {args.center_mhz}")
    if args.manual_gain is not None:
        setup.append(f"GAIN MANUAL {args.manual_gain}")
    if args.fixed_phase_us is not None:
        setup.append(f"CAPPHASE FIXED {args.fixed_phase_us}")

    if args.mode == "trigger":
        from concurrent.futures import ThreadPoolExecutor
        from threading import Event
        from path_timing import bracket_delay, iq_delay, load_iq
        from three_c3 import inventory
        if not args.ports or len(set(ports)) != len(ports) or not 2 <= len(ports) <= 3:
            raise SystemExit("Specify --ports with reference first, then 1-2 receivers")
        if args.manual_gain is None or args.rate_msps not in (16,40,80):
            raise SystemExit("Trigger mode requires fixed gain and a C3 rate")
        boards = inventory(ports,args.baud,["RX"]*len(ports))
        (out_dir/"boards.json").write_text(json.dumps({"boards":boards},indent=2))
        setup=[f"FREQ {args.center_mhz}", f"GAIN MANUAL {args.manual_gain}", "CAPPHASE OFF"]
        for rep in range(1,args.repeat+1):
            sub=out_dir if args.repeat==1 else out_dir/f"round_{rep:02d}"
            sub.mkdir(parents=True,exist_ok=True)
            ready=[Event() for _ in ports]
            with ThreadPoolExecutor(max_workers=len(ports)) as pool:
                jobs=[pool.submit(pull_cap20, port,args.baud,args.n,args.rate_msps,
                                  sub/NODE_LABELS[i],setup,"ARMCAP {n} {rate}",armed=ready[i])
                      for i,port in enumerate(ports)]
                deadline=time.monotonic()+3
                if not all(e.wait(max(0,deadline-time.monotonic())) for e in ready):
                    raise RuntimeError("Missing ARMED acknowledgment")
                print("ARMED. Apply common external trigger now.",flush=True)
                records=[job.result() for job in jobs]
            reference=load_iq(sub/records[0]['iq_file'])
            estimates={}
            for item in records[1:]:
                try:
                    pair=(reference,load_iq(sub/item['iq_file']),args.rate_msps*1e6)
                    if any(np.max(np.abs(z.real))>=511 or np.max(np.abs(z.imag))>=511 for z in pair[:2]):
                        raise ValueError("Clipped IQ")
                    if args.bracket:
                        estimate=bracket_delay(*pair,args.bracket[:3],args.bracket[3],args.cfo_limit)
                    else:
                        estimate=iq_delay(*pair,args.cfo_limit)
                    estimates[item['port']]=estimate
                except ValueError as err:
                    estimates[item['port']]={"rejected":str(err)}
            (sub/'relative_timing.json').write_text(json.dumps(estimates,indent=2))
            print(estimates)
        return

    if args.mode == "txrx":
        if not args.fixture_confirmed:
            raise SystemExit(
                "Refusing --mode txrx without --fixture-confirmed. "
                "Do not transmit with an antenna attached; use a terminated shielded fixture."
            )
        if len(ports) < 2:
            raise SystemExit("--mode txrx requires at least 2 boards (A=TX, B=observer; optional C=reference).")
        import serial
        import threading
        if not args.ports or len(set(ports)) != len(ports) or len(ports)>3:
            raise SystemExit("Specify distinct --ports in TX, observer, optional reference order")
        if args.rate_msps not in (16,40,80) or not 16 <= args.dwell_us <= 1000:
            raise SystemExit("C3 TXRX needs 16, 40 or 80 MS/s and 16..1000 us dwell")
        if args.manual_gain is None or args.fixed_phase_us is not None:
            raise SystemExit("Use --manual-gain and omit --fixed-phase-us for trigger mode")
        offset = (args.tx_mhz - args.center_mhz)*1000000
        if abs(offset)>5000000 or not 0 < abs(offset) < args.rate_msps*450000:
            raise SystemExit("Select a distinct receiver --center-mhz within Nyquist")
        if not (2412 <= args.tx_mhz <= 2472 and (args.tx_mhz-2412)%5 == 0):
            raise SystemExit("Expected a Wi-Fi channel center")
        if not 50 <= args.lead_us <= 500 or args.n/args.rate_msps < args.lead_us + 240 + 100 + 150 + args.dwell_us:
            raise SystemExit("Need trigger lead, both pulses and settling margin. Try --rate-msps 16")
        setup = [f"FREQ {args.center_mhz}", f"GAIN MANUAL {args.manual_gain}", "CAPPHASE OFF"]
        from three_c3 import inventory, identify
        boards = inventory(ports,args.baud,["FIXTURE_TX"]+["RX"]*(len(ports)-1))
        (out_dir/"boards.json").write_text(json.dumps({"boards":boards},indent=2))
        phase_trials = []
        tx_port, rx_ports = ports[0], ports[1:]
        print(f"3-board TX->RX->TX: TX={tx_port}, RX={rx_ports} (dwell={args.dwell_us} us, backoff={args.tx_backoff_qdb} qdB)")
        for rep in range(1, args.repeat + 1):
            sub = out_dir if args.repeat == 1 else (out_dir / f"round_{rep:02d}")
            sub.mkdir(parents=True, exist_ok=True)
            errors = []
            ready = [threading.Event() for _ in rx_ports]

            def rx_worker(idx, port):
                try:
                    label = NODE_LABELS[idx + 1] if idx + 1 < len(NODE_LABELS) else f"rx{idx+1}"
                    pull_cap20(port, args.baud, args.n, args.rate_msps, sub / label, setup, "ARMCAP {n} {rate}", armed=ready[idx])
                except Exception as exc:
                    errors.append((port, str(exc)))

            threads = [threading.Thread(target=rx_worker, args=(i, rp)) for i, rp in enumerate(rx_ports)]
            for t in threads:
                t.start()
            try:
                deadline = time.monotonic()+4
                if not all(e.wait(max(0, deadline-time.monotonic())) for e in ready) or errors:
                    raise RuntimeError(f"Arm failure {errors}")
                with serial.Serial(tx_port, args.baud, timeout=3) as txdev:
                    txdev.reset_input_buffer()
                    if identify(txdev,"FIXTURE_TX") != boards[0]["id"]:
                        raise RuntimeError("Transmitter changed after preflight")
                    cmd = f"TXRX {args.tx_mhz} 120 {args.dwell_us} 120 {args.tx_backoff_qdb}"
                    txdev.write(f"{cmd} FIXTURE {args.lead_us}\n".encode())
                    response = txdev.readline().decode().strip()
                    if response != cmd.replace("TXRX ", "TXRX OK "):
                        raise RuntimeError(f"Bad TX acknowledgement: {response}")
                    tx_words, tx_info = read_burst(txdev, args.dwell_us*16, "CAP")
                    dwell_iq = cap_mod.decode_words(tx_words)
                    dwell = dwell_quality(dwell_iq)
                    np.save(sub/"tx_dwell.iq.npy", dwell_iq)
                    (sub/"tx_dwell.raw").write_bytes(tx_words.tobytes())
                    (sub/"dwell.json").write_text(json.dumps(dict(command=cmd, lead_us=args.lead_us,
                        rate_msps=16, wire=tx_info, response=response, quality=dwell)))
            finally:
                for t in threads:
                    t.join()
            if errors:
                raise RuntimeError(f"RX capture failed: {errors}")
            jumps = {label: estimate_jump(sub/(label+".raw"), args.rate_msps*1e6,
                                          offset, args.tx_mhz*1e6)
                     for label in NODE_LABELS[1:1+len(rx_ports)]}
            summary = dict(jumps["nodeB"], format="SAWAIZ_C3_TXRX_1", source="hardware",
                           observers=jumps, dwell_quality=dwell, pilot_offset_hz=offset, dwell_us=args.dwell_us)
            summary["ok"] = dwell["ok"] and all(x.get("ok") and not x.get("clipped")
                                and x.get("gap_duration_us",0) >= args.dwell_us-5
                                and min(x["pre_samples"],x["post_samples"]) >= 80*args.rate_msps
                                and min(x["pre_snr_db"],x["post_snr_db"]) >= 12
                                for x in jumps.values())
            if summary["ok"]:
                phase_trials.append([x["delta_phase_deg"] for x in jumps.values()])
            (sub/"txrx_observer.json").write_text(json.dumps(summary, indent=2))
            report = render_mod.render([sub], export_viewers=(rep == args.repeat))
            print(f"Round {rep} dashboard -> {sub / 'dashboard.png'} pass={report.get('acceptance_pass')}")
        if args.repeat > 1:
            stability=dict(rounds=args.repeat,usable=len(phase_trials),observers={})
            if phase_trials:
                means=np.mean(np.exp(1j*np.deg2rad(phase_trials)),axis=0)
                for port,mean in zip(rx_ports,means):
                    stability['observers'][port]=dict(mean_deg=float(np.angle(mean,deg=True)),
                        resultant=float(abs(mean)))
            (out_dir/'txrx_stability.json').write_text(json.dumps(stability,indent=2))
        return

    round_reports = []
    for rep in range(1, args.repeat + 1):
        sub = out_dir if args.repeat == 1 else (out_dir / f"round_{rep:02d}")
        sub.mkdir(parents=True, exist_ok=True)
        for idx, port in enumerate(ports):
            label = NODE_LABELS[idx] if idx < len(NODE_LABELS) else f"node{idx+1}"
            prefix = sub / label
            print(f"[{rep}/{args.repeat}] Pulling {label} from {port} ({args.mode})...")
            if args.mode == "iqalign":
                cap_mod.capture(
                    port, args.baud, args.pilot_hz, args.pilot_rf_hz,
                    args.n, args.rate_msps, prefix, setup,
                    timeout=15.0, query_info=True,
                )
            else:
                pull_cap20(port, args.baud, args.n, args.rate_msps, prefix, setup, args.raw_cmd)
        report = render_mod.render([sub], export_viewers=(rep == args.repeat))
        round_reports.append(report)
        print(f"Dashboard written -> {sub / 'dashboard.png'} pass={report.get('acceptance_pass')}")
        if report["pairwise"]:
            print("Pairwise clock offsets:", report["pairwise"])
    if args.repeat > 1:
        from validate_c3_session import score_repeats
        stability = score_repeats(round_reports)
        (out_dir / "stability.json").write_text(json.dumps(stability, indent=2) + "\n")
        print("Repeat clock stability:", json.dumps(stability["nodes"], indent=2))


if __name__ == "__main__":
    main()
