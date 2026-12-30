"""Optional calibrated receive bridge for one ESPARGOS One, using pyespargos."""
import argparse
import json
import time
from pathlib import Path
import numpy as np

DEST=Path(__file__).resolve().parents[2]/'results/c3_bench/live/csi.json'

def frame(coefficients, channel, spacing):
    data=np.asarray(coefficients)
    if data.shape[:3] != (1,2,4) or data.ndim != 4:
        raise ValueError(f'Expected one 2 × 4 board, received {data.shape}')
    h=data[0].reshape(8,-1)
    if not 8 <= h.shape[-1] <= 256 or not np.isfinite(h).all():
        raise ValueError('Missing or invalid CSI')
    return dict(format='SAWAIZ_CSI_1',layout='4x2',spacing=spacing,mhz=2407+5*channel,
                bw=h.shape[1]*.3125,frames=[np.stack([h.real,h.imag],axis=-1).tolist()],
                received_ms=time.time_ns()//1000000)

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('controller')
    parser.add_argument('--channel',type=int,choices=range(1,14),default=6)
    parser.add_argument('--spacing',type=float,default=.5,help='Element pitch in wavelengths')
    args=parser.parse_args()
    from espargos import Pool
    DEST.parent.mkdir(parents=True,exist_ok=True)
    last=0.
    def receive(packet):
        nonlocal last
        if time.monotonic()-last<.08:return
        data=frame(pool.wifi.apply_calibration(packet,'lltf'),args.channel,args.spacing)
        temp=DEST.with_suffix('.tmp')
        temp.write_text(json.dumps(data,allow_nan=False))
        temp.replace(DEST)
        last=time.monotonic()
    with Pool(args.controller) as pool:
        pool.configure(channel=args.channel,mode='wifi',csi_acquisition={'acquire_csi_force_lltf':True})
        pool.calibrate()
        pool.wifi.measurements.subscribe(receive, accept_when=lambda packet: packet.has_lltf and packet.expected_sensors_present)
        pool.start_processing()
        try:
            while True:time.sleep(1)
        except KeyboardInterrupt:
            pass
if __name__=='__main__':main()
