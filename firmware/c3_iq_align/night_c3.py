"""GPU three-board channel surrogate. No RF transmissions or device access.

Place A and B 0.9 m apart with target midway. C sees the target obliquely.
Loss, reflection coefficients, fixed chip patterns and room rays are assumed,
not material measurements. Compare scenes with paired perturbations.
"""
import csv
import json
from pathlib import Path
import time
import numpy as np
import pyopencl as cl
from simulate_rotation_rates import waveform
from rotate_iq import LEAD_US, N, estimate, compare, payload_match

HERE = Path(__file__).resolve().parent
OUT = HERE/'c3_results'
SITES = np.array([[-.45,0],[.45,0],[.10,.65]])
# transmission amplitude, additional electrical length (m), scattering
SCENES = {'empty':(1.,0.,0.), 'water':(.27,.32,.22),
          'arm':(.41,.19,.16), 'metal':(.055,0.,-.55)}
BATCH=32
REPEATS=192
PATHS=34


def pattern(i,direction):
    # Single fixed antenna with response reduced towards the cable.
    return .77+.23*np.dot(-SITES[i]/np.linalg.norm(SITES[i]),direction)


def channel(tx,rx,mhz,scene):
    a,b=SITES[[tx,rx]]
    rng=np.random.default_rng(1200+min(tx,rx)*10+max(tx,rx))
    d=np.linalg.norm(a-b)
    line=(b-a)/d
    obstructed={tx,rx}=={0,1}
    loss,extra,reflection=SCENES[scene]
    direct=pattern(tx,line)*pattern(rx,-line)/d
    lengths=[d+(extra if obstructed else 0.),np.linalg.norm(a)+np.linalg.norm(b)]
    gain=[direct*(loss if obstructed else 1.),reflection/lengths[1]]
    # Fixed wall, floor and clutter returns. Use reciprocal scatterers.
    for wall in rng.uniform(-3,3,(PATHS-2,2)):
        u,v=wall-a,wall-b
        du,dv=np.linalg.norm(u),np.linalg.norm(v)
        lengths.append(du+dv)
        gain.append(pattern(tx,u/du)*pattern(rx,v/dv)*rng.uniform(.03,.22)*
                    np.exp(1j*rng.uniform(-np.pi,np.pi))/(du+dv))
    delay=np.array(lengths)/299.792458  # microseconds
    phasor=49*np.array(gain)*np.exp(-2j*np.pi*mhz*delay)
    return np.column_stack([phasor.real,phasor.imag,delay,np.zeros(PATHS)]).astype('f')


def device():
    gpu=next(d for p in cl.get_platforms() for d in p.get_devices()
             if 'RTX 3070' in d.name and d.type & cl.device_type.GPU)
    ctx=cl.Context([gpu])
    queue=cl.CommandQueue(ctx,properties=cl.command_queue_properties.PROFILING_ENABLE)
    program=cl.Program(ctx,(HERE/'night_c3.cl').read_text()).build()
    print('OpenCL',gpu.name,gpu.driver_version,flush=True)
    return queue,cl.Kernel(program,'synth')


def generate(queue,kernel,rng,rate,tx,mhz,scene):
    rx=[k for k in range(3) if k!=tx]
    osc=rng.uniform(-10,10,(BATCH,3))
    # Small random frequency drift between marker and pilot, independent LO phases.
    ppm=osc[:,rx]+rng.normal(0,.08,(BATCH,2))
    cfo=mhz*(osc[:,[tx]]-ppm)
    phase=rng.uniform(-np.pi,np.pi,(BATCH,2))
    backoff=rng.uniform(0,160,(BATCH,1))
    start=LEAD_US[rate]+8+backoff+rng.normal(0,12,(BATCH,2))
    params=np.stack([start,ppm,cfo,phase],axis=2).astype('f')
    rays=np.tile([channel(tx,r,mhz,scene) for r in rx],(BATCH,1,1))
    # Receiver gain and small room variation across trials.
    rays[:,:,:2]*=rng.uniform(.92,1.08,(2*BATCH,1,1))
    rays[:,2:,:2]+=rng.normal(0,.045,(2*BATCH,PATHS-2,2))
    pulse=waveform(rng).astype('complex64')
    flags=cl.mem_flags
    inputs=[cl.Buffer(queue.context,flags.READ_ONLY|flags.COPY_HOST_PTR,hostbuf=np.ascontiguousarray(x))
            for x in (pulse,rays,params)]
    samples=np.empty((BATCH,2,N),'<u4')
    out=cl.Buffer(queue.context,flags.WRITE_ONLY,samples.nbytes)
    event=kernel(queue,(samples.size,),None,*inputs,out,np.int32(rate),np.int32(PATHS),
                 np.uint32(rng.integers(0,2**32)))
    cl.enqueue_copy(queue,samples,out,is_blocking=True)
    assert np.all(samples>>20==42) and np.ptp(samples)>0
    return samples,start,cfo,phase,(event.profile.end-event.profile.start)*1e-9


def experiment(queue,kernel,tx,mhz,scene,rate,path):
    # Same draws for scene, rate and channel changes for a given sender.
    rng=np.random.default_rng(240000+tx)
    rows=[]
    gpu_s=0
    saved=False
    for batch in range(REPEATS//BATCH):
        raw,start,cfo,phase,duration=generate(queue,kernel,rng,rate,tx,mhz,scene)
        gpu_s+=duration
        for i,words in enumerate(raw):
            row=dict(trial=len(rows),in_window=int(np.all((start[i]>=8)&(start[i]+40<=N/rate))),
                     valid=0,reason='',amp1='',amp2='',lag_error_ns='',phase_error_deg='',
                     cfo_error_hz='',correlation='')
            try:
                fits=[estimate(w,rate) for w in words]
                row['correlation']=payload_match(words,fits)
                if row['correlation']<.35:
                    raise ValueError('payload mismatch')
                delta=compare(*fits)
                # Errors referred to ADC offsets and LOs, retaining propagation effects.
                row.update(valid=1,amp1=fits[0]['magnitude_adc'],amp2=fits[1]['magnitude_adc'],
                    lag_error_ns=delta['local_lag_ns']-1000*np.diff(start[i])[0],
                    phase_error_deg=(delta['phase_deg']-np.rad2deg(np.diff(phase[i])[0])+180)%360-180,
                    cfo_error_hz=delta['relative_cfo_hz']-np.diff(cfo[i])[0])
                if not saved:
                    np.savez_compressed(path.with_suffix('.npz'),words=words,trial=row['trial'],
                                        start=start[i],cfo=cfo[i],phase=phase[i])
                    saved=True
            except ValueError as exc:
                row['reason']=str(exc)
            rows.append(row)
    with path.with_suffix('.tmp').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    path.with_suffix('.tmp').replace(path)
    return gpu_s


def run():
    OUT.mkdir(exist_ok=True)
    q,k=device()
    jobs=[(tx,f,s,r) for f in [2437,2412,2462,2422,2452,2417,2427,2432,2442,2447,2457]
          for tx in range(3) for r in (40,16,80) for s in SCENES]
    start=time.monotonic()
    count=0
    gpu_s=0.
    summaries=[]
    for j,(tx,mhz,scene,rate) in enumerate(jobs,1):
        path=OUT/f'{mhz}_{tx}_{rate}_{scene}.csv'
        if not path.exists():
            print('Starting',j,path.name,time.ctime(),flush=True)
            gpu_s+=experiment(q,k,tx,mhz,scene,rate,path)
            count+=1
        with path.open() as f:
            rows=list(csv.DictReader(f))
        assert len(rows)==REPEATS
        ok=[v for v in rows if v['valid']=='1']
        row=dict(mhz=mhz,tx=tx,scene=scene,rate=rate,valid=len(ok),total=len(rows),
                 in_window=sum(int(v['in_window']) for v in rows))
        for field in ['amp1','amp2','lag_error_ns','phase_error_deg','cfo_error_hz','correlation']:
            vals=np.array([float(v[field]) for v in ok])
            row[field]=float(np.sqrt(np.mean(vals**2)) if 'error' in field else np.median(vals)) if ok else None
        summaries.append(row)
        with (OUT/'summary.tmp').open('w',newline='') as f:
            w=csv.DictWriter(f,fieldnames=row.keys())
            w.writeheader()
            w.writerows(summaries)
        (OUT/'summary.tmp').replace(OUT/'summary.csv')
        state=dict(done=j,total=len(jobs),last=row,updated=time.ctime(),gpu_seconds=gpu_s,
                   eta_hours=(time.monotonic()-start)*(len(jobs)-j)/max(1,count)/3600)
        (OUT/'progress.tmp').write_text(json.dumps(state,indent=2))
        (OUT/'progress.tmp').replace(OUT/'progress.json')
        print(json.dumps(state),flush=True)


if __name__=='__main__':
    run()
