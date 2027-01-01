"""Finite shielded bench series. Stop on any failed transaction, never retry."""
import argparse
from pathlib import Path
import time
from usb_chirp import capture


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports', nargs=3, required=True)
    p.add_argument('--output', type=Path, required=True)
    p.add_argument('--rounds', type=int, choices=range(1,17), default=1)
    p.add_argument('--play-series', action='store_true')
    args = p.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    for i in range(args.rounds):
        for rate in ((40,80) if i%2==0 else (80,40)):
            path = args.output/f'{rate}-{i:02d}'
            stamp = time.time()
            capture(args.ports, path, play_once=args.play_series, rate=rate, pair=True)
            (path/'start.txt').write_text(str(stamp))
            time.sleep(2)
