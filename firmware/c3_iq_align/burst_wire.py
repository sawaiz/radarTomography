"""ESP-SDR burst_capture.h wire formats. Return canonical little-endian IQ words."""
import zlib
import numpy as np
from capture_c3_iqalign import read_exact


def read_burst(dev, n, command):
    bits = {'CAP': 32, 'CAP20': 20, 'ARM20': 20, 'CAP16': 16}[command]
    header = dev.readline().split()
    if len(header) != 4 or header[0] != b'DATA' or int(header[1]) != n:
        raise ValueError(f'Unexpected capture response {header!r}')
    wire = read_exact(dev, (n * bits + 7) // 8)
    if zlib.crc32(wire) != int(header[2], 16):
        raise ValueError('Burst CRC32 mismatch')
    if bits == 20:
        # Little-endian pairs with three bytes for the last unpaired word.
        b = np.frombuffer(wire + b'\0\0'*(n % 2), 'u1').astype('<u4').reshape(-1, 5)
        words = np.empty(2*len(b), '<u4')
        words[::2] = b[:,0] | b[:,1]<<8 | (b[:,2]&15)<<16
        words[1::2] = b[:,2]>>4 | b[:,3]<<4 | b[:,4]<<12
        words = words[:n]
    elif bits == 16:
        b = np.frombuffer(wire, 'u1').astype('<u4')
        words = b[::2]<<2 | b[1::2]<<12
    else:
        words = np.frombuffer(wire, '<u4')
    return words, dict(wire_bits=bits, crc32=header[2].decode(), elapsed_us=int(header[3]))
