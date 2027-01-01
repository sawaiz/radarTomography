"""Fixed-role shielded pilot experiment. No TX unless explicitly enabled."""
import argparse
from contextlib import ExitStack
from pathlib import Path
import time
from usb_chirp import capture, connect


def series(ports,output,count,play_series):
    if len(set(ports))!=3 or not 1<=count<=32:
        raise ValueError('Three distinct ports and 1–32 captures required')
    output.mkdir(parents=True,exist_ok=False)
    with ExitStack() as stack:
        session = connect(stack,ports)
        for i in range(count):
            if i:
                time.sleep(2)
            mode = 'compact' if i%5==4 else 'raw'
            capture(ports,output/f'80-{i:02d}',play_once=play_series,rate=80,
                    pair=True,rx_rate=16,session=session,pilot=mode)


if __name__=='__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports',nargs=3,required=True,metavar=('TX','SENSE','REFERENCE'))
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--count',type=int,default=1)
    p.add_argument('--play-series',action='store_true')
    series(**vars(p.parse_args()))
