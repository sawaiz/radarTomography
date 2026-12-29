"""Identify three boards by eFuse MAC and exercise the C3 receiver without TX."""
import argparse
import json
from pathlib import Path
import re
import numpy as np
import serial
from burst_wire import read_burst
from capture_c3_iqalign import RATE_CODES, decode_words


def request(dev, command):
    dev.write((command+"\n").encode())
    line = dev.readline().decode("ascii",errors="replace").strip()
    if not line or line.startswith("ERR"):
        raise ValueError(f"{command} failed ({line or 'timeout'}). Check the patched build and port.")
    return line


def identify(dev, expected):
    line = request(dev, "BENCH?")
    match = re.fullmatch(r"BENCH 1 C3 (RX|FIXTURE_TX) ((?:[\da-fA-F]{2}:){5}[\da-fA-F]{2})",line)
    if not match or match[1] != expected:
        raise ValueError(f"Expected C3 {expected}, received {line!r}")
    return match[2].lower()


def inventory(ports, baud, roles):
    if len(set(ports))!=len(ports) or len(ports)!=len(roles):
        raise ValueError("Specify distinct serial ports in role order")
    boards = []
    for port, role in zip(ports,roles):
        with serial.Serial(port,baud,timeout=3) as dev:
            dev.reset_input_buffer()
            uid = identify(dev,role)
            if any(b['id']==uid for b in boards):
                raise ValueError(f"{uid} was already seen on another port")
            boards.append(dict(port=port,id=uid,role=role))
    return boards


def smoke(dev, gain, n):
    limits = request(dev,"LIMITS?")
    if not limits.startswith("LIMITS "):
        raise ValueError(limits)
    lo,hi,step = json.loads(limits[7:])['gain']
    if not lo<=gain<=hi or (gain-lo)%step:
        raise ValueError(f"Choose a gain in {lo}..{hi} step {step}")
    for command in ("FREQ 2412",f"GAIN MANUAL {gain}"):
        if request(dev,command)!="OK":
            raise ValueError(f"Unexpected response to {command}")
    if request(dev,"GAIN?").split()[:3]!=["GAIN","MANUAL",str(gain)]:
        raise ValueError("Gain readback mismatch")
    results=[]
    for rate in (16,40,80):
        dev.write(f"CAP {n} {RATE_CODES[rate]}\n".encode())
        words,meta=read_burst(dev,n,"CAP")
        iq=decode_words(words)
        gains=(words>>20)&255
        clipped=int(np.count_nonzero(np.max(abs(iq),axis=1)>=511))
        spread=iq.std(axis=0)
        stable=bool(np.all(gains==gains[0]))
        results.append(dict(rate_msps=rate, samples=n, iq_sd=spread.tolist(), clipped=clipped,
                            fixed_gain=stable, gain_bits=int(gains[0]), **meta,
                            ok=bool(stable and not clipped and np.all(spread>0))))
    return results


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--ports",nargs=3,required=True,metavar=("A","B","C"))
    p.add_argument("--baud",type=int,default=2000000)
    p.add_argument("--gain",type=int,default=42)
    p.add_argument("--output",type=Path,required=True)
    p.add_argument("--check-map",type=Path,help="Require the same A/B/C identities as a prior run")
    args=p.parse_args()
    boards=inventory(args.ports,args.baud,["RX"]*3)
    if args.check_map:
        previous=json.loads(args.check_map.read_text())["boards"]
        if [b['id'] for b in previous] != [b['id'] for b in boards]:
            raise SystemExit("Board order changed. Match --ports to the saved A/B/C identities.")
    for label,board in zip("ABC",boards):
        board["label"]=label
        try:
            with serial.Serial(board["port"],args.baud,timeout=4) as dev:
                dev.reset_input_buffer()
                if identify(dev,"RX")!=board["id"]:
                    raise ValueError("Board changed during check")
                board["rates"]=smoke(dev,args.gain,16380)
                board["ok"]=all(r["ok"] for r in board["rates"])
        except (ValueError,TimeoutError,serial.SerialException) as exc:
            board.update(ok=False,error=str(exc))
        print(label,board["id"],"PASS" if board["ok"] else board.get("error","Inspect clipping, gain and IQ spread"))
    ok=all(b['ok'] for b in boards)
    args.output.parent.mkdir(parents=True,exist_ok=True)
    with args.output.open("x") as f:
        json.dump(dict(boards=boards,ok=ok,center_mhz=2412,manual_gain=args.gain),f,indent=2)
    return 0 if ok else 1


if __name__=="__main__":
    raise SystemExit(main())
