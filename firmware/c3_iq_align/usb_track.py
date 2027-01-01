"""Fixed reference, one USB session, bounded shots. Default is receive-only."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import time
from usb_chirp import capture, connect


def series(ports,output,count,play_series):
    if len(set(ports))!=3 or not 1<=count<=32:
        raise ValueError('Three distinct ports and 1–32 captures required')
    from reference_track import Tracker
    tracker = Tracker()
    output.mkdir(parents=True,exist_ok=False)
    with ExitStack() as stack:
        session = connect(stack,ports)
        for i in range(count):
            if i:
                time.sleep(2)
            capture(ports,output/f'80-{i:02d}',play_once=play_series,rate=80,
                    pair=True,rx_rate=80,session=session)
            row = tracker.update(output/f'80-{i:02d}')
            print('Phase reacquired' if row['accepted'] else 'No lock',
                  'previous prediction error (deg)',row.get('predicted_error_deg'),
                  'calibrated pilot residual (deg)',row.get('corrected_deg'),flush=True)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports',nargs=3,required=True,metavar=('TX','SENSE','REFERENCE'))
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--count',type=int,default=1)
    p.add_argument('--play-series',action='store_true')
    series(**vars(p.parse_args()))
