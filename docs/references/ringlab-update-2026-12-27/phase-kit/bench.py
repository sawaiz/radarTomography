"""Save raw frame pairs and compare phase jumps for a known, continuous pilot."""
import argparse, csv, numpy as np
def phase(words,hz):
    def signed(v):
        return ((v.astype(np.int32)&1023)^512)-512
    z=signed(words)-1j*signed(words>>10)
    r=np.exp(2j*np.pi*hz*np.arange(len(z))/80e6)
    r-=r.mean()
    c=np.vdot(r,z)/np.vdot(r,r).real
    noise=np.mean(abs(z-z.mean()-c*r)**2)
    return np.angle(c),10*np.log10((abs(c)**2+1e-12)/(noise+1e-12))
def run():
    import serial
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('port')
    p.add_argument('hz',type=float,help='measured signed pilot offset in I - jQ convention')
    p.add_argument('prefix')
    p.add_argument('--rounds',type=int,default=10)
    p.add_argument('--enable-bench-tx',action='store_true')
    a=p.parse_args()
    if not 100000<=abs(a.hz)<=5000000: p.error('use an offset of 0.1 to 5 MHz')
    modes=['IDLE','FULL','HOLD'] if a.enable_bench_tx else ['IDLE']
    with serial.Serial(a.port,115200,timeout=4) as dev, open(a.prefix+'.csv','x') as out:
        w=csv.writer(out)
        w.writerow('round mode before_cycles switch_cycles ana_pre ana_switch ana_post raw_deg residual_deg fit_pre_db fit_post_db'.split())
        for i in range(a.rounds):
            for m in modes:
                dev.write(('PHASE '+m+'\n').encode())
                line=dev.readline().decode().split()
                if len(line)!=7 or line[:2]!=['PAIR','1024']: raise RuntimeError(line)
                v=list(map(int,line[2:]))
                data=dev.read(8192)
                if len(data)!=8192: raise RuntimeError('short IQ pair')
                x=np.frombuffer(data,dtype='<u4').reshape(2,1024)
                np.save(f'{a.prefix}_{i}_{m}.npy',x)
                (b,q),(e,r)=[phase(z,a.hz) for z in x]
                deg=lambda t:np.degrees(np.angle(np.exp(1j*t)))
                w.writerow([i,m,*v,deg(e-b),deg(e-b-2*np.pi*a.hz*sum(v[:2])/240e6),q,r])
                out.flush()
if __name__=='__main__': run()
