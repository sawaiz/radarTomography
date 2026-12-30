"""Live page for one plugged-in C3, including a scrolling I/Q waterfall.

Open http://127.0.0.1:8765/ while the board is connected. Each new raw capture under results/c3_bench/live adds spectra. Newest time
is at the bottom. A burst is continuous only inside the RAM buffer. A watch
repeats those bursts on a wall-clock interval, with a gap while USB moves
the samples.
"""
from __future__ import annotations

import argparse
import base64
from urllib.parse import urlsplit
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import numpy as np

from render_c3_captures import FULL_SCALE, decode_raw_words

ROOT = Path(__file__).resolve().parents[2]
LIVE = ROOT / "results" / "c3_bench" / "live"
HOST = "127.0.0.1"
PORT = 8765
NFFT = 256
HOP = 128
MAX_ROWS = 480
FLOOR_DB = -100.0
CEIL_DB = 0.0
DEFAULT_MEASURE = {
    "mode": "watch",
    "rate_msps": 16,
    "interval_s": 1,
    "averages": 8,
    "samples": 16380,
    "run": False,
    "center_mhz": 0,
    "gain": -1,
    "wire": "CAP",
    "port": "",
    "fft": 256,
    "repeat": 0,
}

PAGE = ROOT / "apps" / "c3_desktop" / "index.html"
COMPANION = False
CHANGED = threading.Event()
CONFIG_LOCK = threading.RLock()
MAPS = {"replay/change.html", "night1230/vector/compare.html",
        "night1230/nonlinear/density.html", "night1230/density.html"}


def config_path():
    return LIVE / ("console-measure.json" if COMPANION else "measure.json")


def legacy_running():
    path = LIVE / "measure.json"
    return COMPANION and path.exists() and json.loads(path.read_text()).get("run", False)



def ports():
    from serial.tools.list_ports import comports
    return sorted(p.device for p in comports() if p.vid is not None)


def read_measure() -> dict:
    path = config_path()
    if COMPANION and not path.exists():
        path = LIVE / "measure.json"
    data = dict(DEFAULT_MEASURE)
    if path.exists():
        stored = json.loads(path.read_text())
        data.update({k: stored[k] for k in DEFAULT_MEASURE if k in stored})
    data["rate_msps"] = int(data["rate_msps"])
    data["interval_s"] = float(data["interval_s"])
    data["averages"] = int(data["averages"])
    data["samples"] = int(data["samples"])
    data["run"] = bool(data["run"]) and path == config_path()
    if data["mode"] not in ("watch", "burst"):
        data["mode"] = "watch"
    if data["rate_msps"] not in (16, 40, 80):
        data["rate_msps"] = 16
    return read_measure_values(data)


def write_measure(update: dict) -> dict:
    with CONFIG_LOCK:
        answer = _store(update)
        CHANGED.set()
        return answer


def _store(update):
    data = read_measure()
    for key in DEFAULT_MEASURE:
        if key in update:
            data[key] = update[key]
    data = read_measure_values(data)
    temp = LIVE / f"measure-{threading.get_ident()}.tmp"
    temp.write_text(json.dumps(data, indent=2) + "\n")
    temp.replace(config_path())
    return data


def read_measure_values(data: dict) -> dict:
    """Coerce a posted form into the stored types."""
    out = dict(DEFAULT_MEASURE)
    out.update(data)
    out["rate_msps"] = int(out["rate_msps"])
    out["interval_s"] = float(out["interval_s"])
    out["averages"] = int(out["averages"])
    out["samples"] = 16380
    out["run"] = str(out["run"]).lower() in ("1", "true", "yes", "on")
    if out["mode"] not in ("watch", "burst"):
        out["mode"] = "watch"
    if out["rate_msps"] not in (16, 40, 80):
        out["rate_msps"] = 16
    if out["interval_s"] not in (0.0, 1.0, 5.0, 30.0):
        out["interval_s"] = 1.0
    if out["averages"] not in (1, 8, 32):
        out["averages"] = 8
    out["repeat"] = int(out["repeat"])
    if out["repeat"] not in (0,1,5,10,20,40):
        raise ValueError("Invalid repeat count")
    out["fft"] = int(out["fft"])
    out["center_mhz"] = int(out["center_mhz"])
    out["gain"] = int(out["gain"])
    if out["fft"] not in (256, 512, 1024, 2048) or out["wire"] not in ("CAP", "CAP16", "CAP20"):
        raise ValueError("Invalid FFT or burst format")
    if out["center_mhz"] not in [0, *range(2412, 2473, 5)] or not -1 <= out["gain"] <= 79:
        raise ValueError("Invalid tuning or gain")
    return out


class Waterfall:
    """Scroll spectra upward. Watch mode keeps one averaged row per capture."""

    def __init__(self) -> None:
        self.rows: list[np.ndarray] = []
        self.times: list[float] = []
        self.row_ns = []
        self.seen: dict[str, tuple[int, int]] = {}
        self.f_mhz = (-8.0, 8.0)
        self.captures = 0
        self.signature = ""
        self.fft = NFFT
        self.latest = None
        self.raw = None
        self.lock = threading.Lock()

    def ingest(self) -> None:
        measure = read_measure()
        signature = tuple(measure[k] for k in ("mode","averages","fft","rate_msps","center_mhz","port","wire","gain"))
        files = []
        for raw in LIVE.rglob("*.raw"):
            try:
                files.append((raw.stat().st_mtime_ns, raw))
            except FileNotFoundError:
                continue
        files.sort()
        with self.lock:
            if signature != self.signature or any(not Path(k).exists() for k in self.seen):
                self.fft = measure["fft"]
                self.latest = self.raw = None
                self.rows.clear()
                self.times.clear()
                self.row_ns.clear()
                self.seen.clear()
                self.captures = 0
                self.signature = signature
            for _, raw in files:
                if raw.name.startswith("txrx_"):
                    continue
                try:
                    st = raw.stat()
                except FileNotFoundError:
                    continue
                mark = (st.st_mtime_ns, st.st_size)
                if self.seen.get(str(raw)) == mark:
                    continue
                try:
                    added = self._add(raw, measure)
                except (FileNotFoundError, ValueError, OSError):
                    continue
                self.seen[str(raw)] = mark
                if added:
                    self.captures += 1

    def _rate_hz(self, raw: Path) -> float:
        meta_path = raw.with_suffix(".json")
        rate = 40.0
        if meta_path.exists():
            meta = json.loads(meta_path.read_text())
            command = meta.get("command") or {}
            rate = command.get("rate_msps") or meta.get("rate_msps") or rate
        return float(rate) * 1e6

    def _spectra(self, z: np.ndarray) -> np.ndarray:
        zc = z - np.mean(z)
        window = np.hanning(self.fft)
        gain = np.sum(window) * FULL_SCALE
        hops = range(0, len(zc) - self.fft + 1, (self.fft // 2))
        specs = [np.fft.fftshift(np.fft.fft(zc[start:start + self.fft] * window)) / gain for start in hops]
        return np.stack(specs)

    def _scale(self, spec: np.ndarray) -> np.ndarray:
        db = 20.0 * np.log10(np.maximum(np.abs(spec), 1e-6))
        return (np.clip((db - FLOOR_DB) / (CEIL_DB - FLOOR_DB), 0, 1) * 255).astype(np.uint8)

    def _add(self, raw: Path, measure: dict) -> int:
        _words, z, _gains, _clipped = decode_raw_words(raw)
        if len(z) < self.fft:
            return 0
        fs = self._rate_hz(raw)
        if int(fs/1e6) != measure["rate_msps"]:
            return 0
        meta = raw.with_suffix(".json")
        if meta.exists():
            saved = json.loads(meta.read_text())
            if measure["port"] and saved.get("port") != measure["port"]:
                return 0
            if any(saved.get("command", {}).get(k, DEFAULT_MEASURE[k]) != measure[k] for k in ("gain","wire","center_mhz")):
                return 0
        if measure["mode"] == "burst":
            self.rows.clear()
            self.times.clear()
            self.row_ns.clear()
        self.raw = raw
        self.latest = dict(rate=fs/1e6, rms=round(float(np.sqrt(np.mean(abs(z)**2))),2),
                           stamp=raw.stat().st_mtime, clipped=_clipped,
                           iq=np.stack((z.real,z.imag),axis=1)[::max(1,len(z)//750)].tolist())
        self.f_mhz = (-fs / 2e6, fs / 2e6)
        specs = self._spectra(z)
        stamp = raw.stat().st_mtime
        if measure["mode"] == "burst" and measure["averages"] == 1:
            rows = [self._scale(spec) for spec in specs]
            times = [stamp + i * (self.fft // 2) / fs for i in range(len(rows))]
        else:
            group = max(1, measure["averages"])
            rows = []
            times = []
            for start in range(0, len(specs), group):
                block = specs[start:start + group]
                power = np.mean(np.abs(block) ** 2, axis=0)
                rows.append(self._scale(np.sqrt(power)))
                times.append(stamp + (start + 0.5 * len(block)) * (self.fft // 2) / fs)
        self.rows.extend(rows)
        self.times.extend(times)
        self.row_ns.extend([raw.stat().st_mtime_ns]*len(times))
        if len(self.rows) > MAX_ROWS:
            extra = len(self.rows) - MAX_ROWS
            del self.rows[:extra]
            del self.times[:extra]
            del self.row_ns[:extra]
        return len(rows)

    def payload(self) -> dict:
        self.ingest()
        measure = read_measure()
        with self.lock:
            span = 0.0 if len(self.times) < 2 else self.times[-1] - self.times[0]
            body = {
                "rows": len(self.rows),
                "bins": self.fft,
                "latest": self.latest,
                "row_ns": list(self.row_ns),
                "last_ns": self.row_ns[-1] if self.row_ns else 0,
                "captures": self.captures,
                "rows_b64": "" if not self.rows else base64.b64encode(np.stack(self.rows).tobytes()).decode("ascii"),
                "f_mhz": [round(self.f_mhz[0], 3), round(self.f_mhz[1], 3)],
                "floor_db": FLOOR_DB,
                "ceil_db": CEIL_DB,
                "mode": measure["mode"],
                "span_s": span,
            }
            return body


WATERFALL = Waterfall()


def _status() -> dict:
    path = LIVE / "status.json"
    if path.exists():
        data = json.loads(path.read_text())
    else:
        data = {"state": "waiting", "detail": "No bench status yet."}
    companion = LIVE / "console-status.json"
    if COMPANION and companion.exists() and (not path.exists() or companion.stat().st_mtime > path.stat().st_mtime):
        data.update(json.loads(companion.read_text()))
    log = data.get("log_path")
    if log and Path(log).exists():
        lines = Path(log).read_text(errors="replace").splitlines()
        data["log"] = "\n".join(lines[-40:])
    return data


def _write_status(state: str, detail: str, **extra) -> None:
    path = LIVE / ("console-status.json" if COMPANION else "status.json")
    data = json.loads(path.read_text()) if path.exists() else {}
    data.update({"state": state, "detail": detail, **extra})
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(data, indent=2) + "\n")
    temp.replace(path)


def _capture_once(measure: dict) -> None:
    import serial
    from burst_wire import read_burst
    from capture_c3_iqalign import RATE_CODES

    available = ports()
    if not available:
        raise RuntimeError("No ESP USB port is connected.")
    port = measure["port"] or next((p for p in available if "usbmodem" in p), "")
    if port not in available:
        raise RuntimeError("Select an available ESP-SDR serial port.")
    samples = measure["samples"]
    rate = measure["rate_msps"]
    folder = LIVE / ("console-watch" if COMPANION else "watch")
    folder.mkdir(parents=True, exist_ok=True)
    with serial.Serial(port, 2000000, timeout=3, exclusive=True) as dev:
        if hasattr(dev, "reset_input_buffer"):
            dev.reset_input_buffer()
        setup = []
        if measure["center_mhz"]:
            setup.append(f"FREQ {measure['center_mhz']}")
        if measure["gain"] >= 0:
            setup.append(f"GAIN MANUAL {measure['gain']}")
        for command in setup:
            dev.write((command+"\n").encode())
            reply = dev.readline().strip()
            if not reply or reply.startswith(b"ERR"):
                raise RuntimeError(f"{command} failed: {reply!r}")
        wire = measure["wire"]
        dev.write(f"{wire} {samples} {RATE_CODES[rate]}\n".encode())
        words, meta = read_burst(dev, samples, wire)
    stamp = time.time_ns()
    raw = folder / f"{stamp}.raw"
    temp = raw.with_suffix(".tmp")
    temp.write_bytes(words.astype("<u4").tobytes())
    (folder / f"{stamp}.json").write_text(json.dumps({
        "format": "SAWAIZ_C3_CAP_1",
        "source": "hardware",
        "port": port,
        "host_time_unix_ns": stamp,
        "command": {k: measure[k] for k in ("samples","rate_msps","center_mhz","wire","gain")},
        "raw_file": raw.name,
        **meta,
    }, indent=2) + "\n")
    temp.replace(raw)
    old = sorted(folder.glob("*.raw"))
    for path in old[:-40]:
        path.unlink(missing_ok=True)
        path.with_suffix(".json").unlink(missing_ok=True)
    window_ms = samples / rate / 1e3
    _write_status(
        "capturing",
        f"Watch on {port} at {rate} MS/s. Each burst is continuous for {window_ms:.3f} ms.",
        port=port, chip="ESP32 USB", image="c3-rx CAP",
        capture=f"every {measure['interval_s']} s",
    )


def _watch() -> None:
    active = False
    count = 0
    while True:
        if CHANGED.is_set():
            count = 0
            CHANGED.clear()
        measure = read_measure()
        if not measure["run"]:
            if active:
                active = False
                _write_status("stopped", "Capture stopped.")
            time.sleep(0.4)
            continue
        try:
            if legacy_running():
                raise RuntimeError("Stop the original watch before using this receiver.")
            _capture_once(measure)
            active = True
            count += 1
            if measure["repeat"] and count >= measure["repeat"]:
                with CONFIG_LOCK:
                    if not CHANGED.is_set():
                        write_measure({"run": False})
                        active = False
                        _write_status("complete", f"Captured {count} burst(s).")
                continue
        except Exception as exc:
            active = False
            stopped = read_measure()
            stopped["run"] = False
            write_measure(stopped)
            _write_status("fail", f"Watch stopped: {exc}")
            continue
        CHANGED.wait(max(0.0, measure["interval_s"]))


def _viewer() -> dict:
    path = LIVE / "viewer.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text())


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt: str, *args) -> None:
        return

    def _send(self, body: bytes, content_type: str) -> None:
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self) -> None:  # noqa: N802
        if self.path.startswith("/maps/") and self.path[6:] in MAPS:
            path = ROOT / "results" / "tomography" / self.path[6:]
            if not path.is_file():
                self.send_error(404)
                return
            self._send(path.read_bytes(), "text/html; charset=utf-8")
        elif self.path == "/api/csi":
            path = LIVE / "csi.json"
            if path.exists() and time.time()-path.stat().st_mtime < 4:
                self._send(path.read_bytes(),"application/json")
            else:
                self._send(b"{}","application/json")
        elif self.path == "/api/hardware":
            self._send(json.dumps(dict(ports=ports(),companion=COMPANION)).encode(),"application/json")
        elif self.path == "/api/latest.raw":
            raw = WATERFALL.raw
            if raw and raw.is_file():
                self._send(raw.read_bytes(),"application/octet-stream")
            else:
                self.send_error(404)
        elif self.path.startswith("/api/status"):
            self._send(json.dumps(_status()).encode(), "application/json")
        elif self.path.startswith("/api/measure"):
            self._send(json.dumps(read_measure()).encode(), "application/json")
        elif self.path.startswith("/api/viewer"):
            self._send(json.dumps(_viewer()).encode(), "application/json")
        elif self.path.startswith("/api/waterfall"):
            self._send(json.dumps(WATERFALL.payload()).encode(), "application/json")
        else:
            html = PAGE.read_text().replace('data-live="false"', 'data-live="true"', 1)
            self._send(html.encode(), "text/html; charset=utf-8")

    def do_POST(self) -> None:  # noqa: N802
        if not self.path.startswith("/api/measure"):
            self.send_error(404)
            return
        origin = self.headers.get("Origin")
        if (origin and urlsplit(origin).netloc != self.headers.get("Host")) or self.headers.get_content_type() != "application/json":
            self.send_error(403)
            return
        try:
            size = int(self.headers.get("Content-Length", "0"))
            if not 0 < size <= 4096:
                raise ValueError
            update = json.loads(self.rfile.read(size))
            if not isinstance(update, dict):
                raise ValueError
            if update.get("run") and legacy_running():
                self.send_error(409)
                return
            self._send(json.dumps(write_measure(update)).encode(), "application/json")
        except (ValueError,TypeError):
            self.send_error(400)


def main() -> None:
    global COMPANION
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=PORT)
    parser.add_argument("--companion", action="store_true", help="Separate controls while a legacy dashboard exists. Do not start both watches.")
    args = parser.parse_args()
    COMPANION = args.companion
    LIVE.mkdir(parents=True, exist_ok=True)
    server = ThreadingHTTPServer((HOST, args.port), Handler)
    if read_measure()["run"]:
        write_measure({"run": False})
    threading.Thread(target=_watch, daemon=True).start()
    print(f"http://{HOST}:{args.port}/", flush=True)
    server.serve_forever()


if __name__ == "__main__":
    main()
