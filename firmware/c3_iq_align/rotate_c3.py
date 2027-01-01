"""Rotate three or four USB C3s through one ESP-NOW sender and raw IQ observers."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import numpy as np
from contextlib import ExitStack
import json
from pathlib import Path
import re
import secrets
import time
import serial
from burst_wire import read_burst
from reference_radar import packet_report
from rotate_iq import N, LEAD_US, estimate, compare, payload_match

LABELS = 'ABCD'


def command(dev, line):
    dev.write((line+'\n').encode('ascii'))
    return dev.readline().decode('ascii',errors='replace').strip()


def connect(stack, port, baud, expected):
    deadline=time.monotonic()+12
    dev=serial.Serial(port=None, baudrate=baud, timeout=.45, write_timeout=2)
    dev.dtr=dev.rts=False
    dev.port=port
    stack.callback(dev.close)
    while time.monotonic()<deadline:
        try:
            if not dev.is_open:
                dev.open()
            dev.reset_input_buffer()
            response=command(dev,'ROTATE?')
            match=re.fullmatch(r'ROTATE [12] ((?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}) (READY|RESET)',response)
            if match:
                uid=match[1].lower()
                if expected and uid!=expected:
                    raise ValueError(f'{port} board changed')
                if match[2]=='READY':
                    dev.timeout=6
                    dev.interval_us=30000 if response.startswith('ROTATE 2 ') else 20000
                    return dev,uid
                command(dev,'ROTATE RESET')
                dev.close()
                time.sleep(1)
            elif response.startswith('ERR'):
                raise ValueError(f'{port} needs c3-rotate firmware')
        except serial.SerialException:
            dev.close()
        time.sleep(.15)
    raise TimeoutError(f'{port}: no rotation handshake')


def trigger_lead(rate,late80):
    if late80 and rate!=80:
        raise ValueError('--late-80 requires --rate-msps 80')
    return 16 if late80 else LEAD_US[rate]


def read_capture(dev,token,lead):
    fields=dev.readline().split()
    if len(fields)!=4 or fields[:2]!=[b'PILOT',token.encode()]:
        raise ValueError(f'pilot header {fields!r}')
    raw,meta=read_burst(dev,N,'CAP')
    meta.update(marker_us=int(fields[2]), adc_start_us=int(fields[3]))
    meta["launch_offset_us"]=meta["adc_start_us"]-meta["marker_us"]-(dev.interval_us-lead)
    return raw,meta


def slot(devices, ids, tx, gain, directory, rate=16, late80=False):
    lead=trigger_lead(rate,late80)
    token=f'{1+secrets.randbelow(0xffffffff):08x}'
    rx=[k for k in devices if k!=tx]
    report=dict(rate_msps=rate,lead_us=lead,tx=tx,rx=rx,token=token,captures={},ok=False)
    directory.mkdir()
    try:
        for k in rx:
            # Keep compatibility with the first 16 MS/s firmware.
            if rate==16:
                response=command(devices[k],f'ROTATE RX {token} {ids[tx]} {gain}')
                expected='ARMED'
            else:
                verb='LATE' if late80 else 'IQ'
                response=command(devices[k],f'ROTATE {verb} {token} {ids[tx]} {gain} {rate}')
                expected=f'ARMED {rate} {lead}'
            if response!=expected:
                raise ValueError(f'{k} failed to arm: {response}')
        response=command(devices[tx],f'ROTATE TX {token}')
        if response!='SENT '+token:
            raise ValueError(f'{tx} send failed: {response}')
        raw=[]
        # Drain all USB streams immediately. Preserve a good single capture
        # even if its partner timed out or failed CRC.
        errors=[]
        with ThreadPoolExecutor(max_workers=len(rx)) as pool:
            jobs={k:pool.submit(read_capture,devices[k],token,lead) for k in rx}
            for k,job in jobs.items():
                try:
                    words,meta=job.result()
                except (ValueError,TimeoutError,serial.SerialException) as exc:
                    errors.append(f'{k}: {exc}')
                    continue
                words.tofile(directory/(k+'.raw'))
                report['captures'][k]=meta
                raw.append(words)
        if errors:
            raise ValueError('; '.join(errors))
        fits=[]
        for k,words in zip(rx,raw):
            fit=estimate(words,rate)
            report['captures'][k].update(fit)
            fits.append(fit)
        report['payload_pairs']={rx[i]+rx[j]:payload_match([raw[i],raw[j]],[fits[i],fits[j]])
                                 for i in range(len(rx)) for j in range(i+1,len(rx))}
        report['payload_match']=min(report['payload_pairs'].values())
        if report['payload_match']<.35:
            raise ValueError('low shared-payload correlation')
        report['reference_pairs']=packet_report(rx,raw,fits,rate)
        report.update(ok=True,second_minus_first=compare(*fits[:2]),
                      relative_to_first={k:compare(fits[0],fit) for k,fit in zip(rx[1:],fits[1:])})
    except (ValueError,TimeoutError,serial.SerialException) as exc:
        report['error']=str(exc)
    finally:
        (directory/'slot.json').write_text(json.dumps(report,indent=2,allow_nan=False))
    return report


def launch_stats(results):
    """Include CRC-valid captures even when the packet missed the IQ window."""
    stats={}
    for label in LABELS:
        offsets=[s['captures'][label]['launch_offset_us'] for s in results
                 if label in s['captures']]
        if offsets:
            stats[label]=dict(count=len(offsets),median_us=float(np.median(offsets)),
                              min_us=min(offsets),max_us=max(offsets))
    return stats


def repeatability(results):
    stats={}
    for tx in LABELS:
        rows=[s['second_minus_first'] for s in results if s['ok'] and s['tx']==tx]
        if len(rows)<2:
            continue
        phases=np.deg2rad([r['phase_deg'] for r in rows])
        stats[tx]=dict(count=len(rows), phase_concentration=abs(np.exp(1j*phases).mean()),
                       local_lag_sd_ns=np.std([r['local_lag_ns'] for r in rows],ddof=1),
                       amplitude_sd_db=np.std([r['amplitude_db'] for r in rows],ddof=1))
    return stats


def run(ports, baud, gain, rounds, output, rate=16, late80=False):
    if rate not in LEAD_US:
        raise ValueError("unsupported sample rate")
    if len(ports) not in (3,4) or len(set(ports))!=len(ports) or not 0<=gain<=79 or rounds<1:
        raise ValueError('require three or four distinct ports, gain 0..79 and positive rounds')
    lead=trigger_lead(rate,late80)
    output.mkdir(parents=True,exist_ok=False)
    labels=LABELS[:len(ports)]
    ids={}
    results=[]
    for i in range(rounds):
        for tx in labels:
            with ExitStack() as stack:
                devices={}
                for k,port in zip(LABELS,ports):
                    devices[k],ids[k]=connect(stack,port,baud,ids.get(k))
                if len({dev.interval_us for dev in devices.values()})!=1:
                    raise ValueError('mixed 20 and 30 ms firmware intervals')
                if len(set(ids.values()))!=len(ports):
                    raise ValueError('duplicate C3 identity')
                try:
                    result=slot(devices,ids,tx,gain,output/f'{i:03d}-{tx}',rate,late80)
                    results.append(result)
                    print(i,tx,json.dumps(result.get('second_minus_first',result.get('error'))),flush=True)
                    summary=dict(boards=ids,interval_us=devices[tx].interval_us,center_mhz=2412,rate_msps=rate,lead_us=lead,gain=gain,slots=results,
                                 launch_offset=launch_stats(results),repeatability=repeatability(results),
                                 complete=len(results)==rounds*len(ports),valid=sum(s['ok'] for s in results))
                    (output/'session.json').write_text(json.dumps(summary,indent=2,allow_nan=False))
                finally:
                    # After direct PHY access the next role must boot cleanly.
                    for dev in devices.values():
                        try:
                            dev.write(b'ROTATE RESET\n')
                        except serial.SerialException:
                            pass
            time.sleep(1.3)
    return all(s['ok'] for s in results)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports',nargs='+',required=True)
    p.add_argument('--baud',type=int,default=2000000)
    p.add_argument('--gain',type=int,default=42)
    p.add_argument('--rate-msps',dest='rate',type=int,choices=sorted(LEAD_US),default=16)
    p.add_argument('--late-80',action='store_true',dest='late80',
                   help='At 80 MS/s only, arm 16 us before the request instead of 32 us')
    p.add_argument('--rounds',type=int,default=1)
    p.add_argument('--output',type=Path,required=True)
    args=p.parse_args()
    raise SystemExit(0 if run(**vars(args)) else 1)
