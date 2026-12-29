"""Host checks for the bench transport, IQ timing, packet timing and matched simulation DFT."""
import io
import sys
import tempfile
import zlib
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).resolve().parent/'firmware/c3_iq_align'))
from burst_wire import read_burst
from path_timing import bracket_delay, iq_delay, sweep_delay, packet_timing
from em.torso32.analyze_overnight import match_windows


def check():
    for n in (1,2,3,16380):
        words=np.random.default_rng(n).integers(0,2**20,n,dtype='<u4')
        parts=[(int(a)+(int(b)<<20)).to_bytes(5,'little') for a,b in zip(words[::2],words[1::2])]
        data=b''.join(parts)+(int(words[-1]).to_bytes(3,'little') if n%2 else b'')
        for cmd,wire in [('CAP20',data), ('CAP',words.tobytes())]:
            frame=f'DATA {n} {zlib.crc32(wire):08x} 111\n'.encode()+wire
            np.testing.assert_array_equal(read_burst(io.BytesIO(frame),n,cmd)[0],words)
            with np.testing.assert_raises(ValueError):
                read_burst(io.BytesIO(frame[:-1]+bytes([frame[-1]^1])),n,cmd)
    with tempfile.TemporaryDirectory() as d:
        p=Path(d)/'packets.csv'
        p.write_text('who,what,id,ts/value\nmeta,meta,E,6\na,s,0,0\nb,r,0,1500\n'
                     'b,s,1,51500\na,r,1,52000\na,s,2,102000\nb,r,2,103500\nb,s,3,110000\n')
        result=packet_timing(p)
        assert result['median_ps']==1000 and result['incomplete']==1
    f=np.arange(2.4e9,2.481e9,5e6)
    np.testing.assert_allclose(sweep_delay(f,np.ones(len(f)),np.exp(-2j*np.pi*f*2.1e-9))['group_delay_ps'],2100)
    rng=np.random.default_rng(7)
    x=np.zeros(1024,complex)
    x[200:800]=rng.normal(size=600)+1j*rng.normal(size=600)
    x=np.fft.ifft(np.fft.fft(x)*(abs(np.fft.fftfreq(len(x)))<.32))
    y=np.fft.ifft(np.fft.fft(x)*np.exp(-2j*np.pi*np.fft.fftfreq(len(x))*4.125))
    y*=np.exp(2j*np.pi*12000*np.arange(len(y))/40e6)
    m=iq_delay(x,y,40e6,20000)
    print(m)
    assert abs(m['lag_samples']-4.125)<.002 and abs(m['cfo_hz']-12000)<100
    delayed=lambda lag:np.fft.ifft(np.fft.fft(x)*np.exp(-2j*np.pi*np.fft.fftfreq(len(x))*lag))
    for bias in (-4,12):
        z=np.concatenate([delayed(bias+s) for s in (0,.04,.04)])
        fit=bracket_delay(np.tile(x,3),z,40e6,[0,1024,2048],1024)
        assert abs(fit['excess_delay_ps']-500)<10 and abs(fit['relative_sample_rate_ppm']-19.53125)<.1
    with np.testing.assert_raises(ValueError):
        iq_delay(x, np.concatenate([x,x]), 40e6)
    tone=np.exp(1j*.3*np.arange(len(x)))
    with np.testing.assert_raises(ValueError):
        iq_delay(tone,tone,40e6)
    cases=[dict(rx=[1], f_GHz=[2.437], time_s=np.arange(k)*1e-11, field=np.ones((1,k,2))) for k in (8,9,7)]
    assert match_windows(cases)[0]==7
    np.testing.assert_array_equal(cases[0]['iq'],cases[2]['iq'])
    cases[0]['time_s']+=1e-14
    with np.testing.assert_raises(ValueError):
        match_windows(cases)
    print('PASS: wire framing, corruption, DS-TWR, sweep phase, broadband delay/CFO, CW ambiguity, matched DFT')


if __name__=='__main__':
    check()
