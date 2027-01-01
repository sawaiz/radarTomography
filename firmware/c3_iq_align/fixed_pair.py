"""One fixed ESP-NOW sender and two 16 MS/s observers, no GPIO."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import ExitStack
import json
from pathlib import Path
import secrets
import time

from rotate_c3 import command, connect, N, read_burst, serial


def drain(dev, key, token, count, folder):
    rows = []
    tx = key == 'A'
    for i in range(count):
        fields = dev.readline().decode('ascii', errors='replace').split()
        if len(fields) != 5 or fields[:3] != ['PAIR' if tx else 'IQPAIR', token, str(i)]:
            raise ValueError(f'{key} turn {i}: {fields!r}')
        a, b = map(int, fields[3:])
        if tx:
            row = dict(first_us=a, second_us=b)
        else:
            words, row = read_burst(dev, N, 'CAP')
            words.tofile(folder/f'{i:03}-{key}.raw')
            row.update(deadline_us=a, start_us=b)
        rows.append(row)
        (folder/f'{key}.json').write_text(json.dumps(rows, indent=2))
    return rows


def capture(ports, output, gain=44, count=12, gap=0):
    if len(set(ports)) != 3 or len(ports)!=3 or not 1<=count<=16 or not 0<=gap<=200 or not 0<=gain<=79:
        raise ValueError('Need three ports, count 1–16, gap 0–200 us and gain 0–79')
    token = f'{1+secrets.randbelow(0xffffffe0):08x}'
    output.mkdir(parents=True, exist_ok=False)
    with ExitStack() as stack:
        devices, ids = {}, {}
        for k, port in zip('ABC', ports):
            devices[k], ids[k] = connect(stack, port, 2000000, None)
        if len(set(ids.values())) != 3 or any(command(d,'ROTATE PAIR?')!='PAIR 1 16 350000 160'
                                             for d in devices.values()):
            raise ValueError('Need three distinct fixed-pair devices')
        (output/'settings.json').write_text(json.dumps(dict(boards=ids, count=count, gain=gain,
            gap_us=gap, rate_msps=16, token=token, period_us=350000), indent=2))
        try:
            for k in 'BC':
                reply = command(devices[k],f'ROTATE HOLD {token} {ids["A"]} {gain} {count}')
                if reply != 'ARMED PAIR':
                    raise ValueError(f'{k} arm: {reply}')
            with ThreadPoolExecutor(max_workers=3) as pool:
                devices['A'].write(f'ROTATE SEND {token} {count} {gap}\n'.encode())
                jobs = [pool.submit(drain,d,k,token,count,output) for k,d in devices.items()]
                for job in jobs:
                    job.result()
        finally:
            # One reset at the end of the series, never between its pairs.
            for dev in devices.values():
                try:
                    dev.write(b'ROTATE RESET\n')
                except serial.SerialException:
                    pass
    print(output, count, 'pairs received')
    time.sleep(1.3)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--ports', nargs=3, required=True, metavar=('TX','RX1','RX2'))
    p.add_argument('--gain', type=int, default=44)
    p.add_argument('--count', type=int, default=12)
    p.add_argument('--gap', type=int, default=0, help='extra delay between send requests, us')
    p.add_argument('--output', type=Path, required=True)
    capture(**vars(p.parse_args()))
