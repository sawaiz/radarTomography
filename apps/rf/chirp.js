// Baseband units: microseconds, MHz, radians. Interleaved complex arrays.
const Lab = (() => {
 const modes=['Wi-Fi L-LTF','Continuous pilot','Linear up','Up / down','Phase-coded quartet']
 const tau=2*Math.PI
 const signs=[1,1,-1,-1,1,1,-1,1,-1,1,1,1,1,1,1,-1,-1,1,1,-1,1,-1,1,1,1,1,0,1,-1,-1,1,1,-1,1,-1,1,-1,-1,-1,-1,-1,1,1,-1,-1,1,-1,1,-1,1,1,1,1]
 function make(mode,fs,B=10,T=51.2){
  if(mode===0)T=8
  const parts=[1,1,1,2,4][mode],n=Math.round(fs*T/parts)*parts
  T=n/fs
  const d=T/parts
  function sample(t){
   if(mode===1)return [Math.cos(tau*t*1.25),Math.sin(tau*t*1.25)]
   if(t<0||t>=T)return [0,0]
   if(!mode){
    let a=0,b=0
    for(let k=fs===16?-25:-26;k<=(fs===16?25:26);k++){
     const w=tau*k*(t-1.6)/3.2
     a+=signs[k+26]*Math.cos(w);b+=signs[k+26]*Math.sin(w)
    }
    const scale=Math.sqrt(fs===16?50:52)
    return [a/scale,b/scale]
   }
   const j=Math.min(parts-1,Math.floor(t/d)),x=t-j*d
   const angle=Math.PI*B*x*(x/d-1)*(j%2?-1:1)
   const gain=(j===3?-1:1)*Math.min(1,t/.25,(T-t)/.25)
   return [gain*Math.cos(angle),gain*Math.sin(angle)]
  }
  // 32-bit modular phase and frequency accumulators. Midpoint first step.
  const ref=new Float64Array(2*n),freq=[],M=2**32
  for(let i=0,phase=0,step=0,delta=0;i<n;i++){
   const j=Math.floor(i*parts/n)
   if(mode<2){ref.set(sample(i/fs),2*i);freq.push(mode?1.25:0);continue}
   if(i===Math.round(j*d*fs)){
    const sign=j%2?-1:1
    phase=j===3?M/2:0
    delta=Math.round(sign*B*M/(fs*fs*d))
    step=Math.round(-sign*B*M/(2*fs)+delta/2)
   }
   const gain=Math.min(1,i/fs/.25,(T-i/fs)/.25)
   ref[2*i]=gain*Math.cos(tau*phase/M);ref[2*i+1]=gain*Math.sin(tau*phase/M)
   freq.push(step*fs/M)
   phase=(phase+step)>>>0;step+=delta
  }
  return {mode,fs,B,T,n,sample,ref,freq}
 }
 function simulate(w,opt,random=Math.random){
  const {fs,n,sample}=w, size=n+Math.ceil(4*fs),x=new Float64Array(2*size)
  const {delay,phase,cfo,ppm=0,echo=0,echoPhase=1,echoDelay=.065,snr=20}=opt
  const ar=echo*Math.cos(echoPhase),ai=echo*Math.sin(echoPhase)
  const noise=10**(-snr/20)
  const quant=v=>Math.max(-512,Math.min(511,Math.round(v*70)))/70
  for(let i=0;i<size;i++){
   const t=i/fs/(1+ppm/1e6)-delay
   const [u,v]=sample(t),[r,s]=echo?sample(t-echoDelay):[0,0]
   const a=u+ar*r-ai*s,b=v+ai*r+ar*s,z=phase+tau*cfo*t/1e6
   const g=noise*Math.sqrt(-Math.log(1-random())),h=tau*random()
   x[2*i]=quant(a*Math.cos(z)-b*Math.sin(z)+g*Math.cos(h))
   x[2*i+1]=quant(b*Math.cos(z)+a*Math.sin(z)+g*Math.sin(h))
  }
  return x
 }
 function fft(a,sign=-1){
  const n=a.length/2
  for(let i=1,j=0;i<n;i++){
   let bit=n>>1
   while(j&bit){j^=bit;bit>>=1}j^=bit
   if(i<j)for(let k=0;k<2;k++){
    const v=a[2*i+k];a[2*i+k]=a[2*j+k];a[2*j+k]=v
   }
  }
  for(let h=1;h<n;h*=2){
   const c=Math.cos(Math.PI/h),s=sign*Math.sin(Math.PI/h)
   for(let p=0;p<n;p+=2*h){
    let u=1,v=0
    for(let j=2*p;j<2*(p+h);j+=2){
     const l=j+2*h,r=a[l]*u-a[l+1]*v,t=a[l]*v+a[l+1]*u
     a[l]=a[j]-r;a[l+1]=a[j+1]-t;a[j]+=r;a[j+1]+=t
     const x=u*c-v*s;v=u*s+v*c;u=x
    }
   }
  }
  return a
 }
 const power=(x,j)=>x[2*j]**2+x[2*j+1]**2
 const refine=(a,b,c)=>b>Math.max(a,c) ? .5*(a-c)/(a-2*b+c) : a>c ? -1 : c>a ? 1 : 0
 function analyze(w,x,plots=false){
  const {mode,n,fs,T,ref}=w,N=2**Math.ceil(Math.log2(x.length/2+n))
  if(x.length<2*n)throw Error('Recording shorter than reference')
  const X=new Float64Array(2*N),R=new Float64Array(2*N),buf=new Float64Array(2*N)
  X.set(x);R.set(ref);fft(X);fft(R)
  // Shift received FFT by integer bins. Scan ±125 kHz and fully captured lags.
  const hz=fs*1e6/N,limit=Math.ceil(125000/hz),end=x.length/2-n
  let lag=0,best=-1,bin=0
  function match(k){
   for(let i=0;i<N;i++){
    const j=2*((i+k+N)%N),l=i*2
    buf[l]=X[j]*R[l]+X[j+1]*R[l+1]
    buf[l+1]=X[j+1]*R[l]-X[j]*R[l+1]
   }
   fft(buf,1)
  }
  if(mode!==1)for(let k=-limit;k<=limit;k++){
   match(k)
   for(let j=0;j<=end;j++){
    const p=power(buf,j)
    if(p>best){best=p;lag=j;bin=k}
   }
  }
  // Continuous pilot has no burst epoch. Measure phase at buffer sample zero.
  // Local continuous search uses the analytic reference on a fixed inner window.
  const left=mode===1?0:Math.ceil(.15*fs),right=n-left
  function fit(d,f){
   let re=0,im=0,energy=0
   const z=-tau*f/(fs*1e6),c=Math.cos(z),s=Math.sin(z)
   let u=Math.cos(z*(left-d)),v=Math.sin(z*(left-d))
   for(let i=left;i<right;i++){
    const j=2*(lag+i),a=x[j]*u-x[j+1]*v,b=x[j]*v+x[j+1]*u
    const l=2*i
    re+=a*template[l]+b*template[l+1];im+=b*template[l]-a*template[l+1]
    energy+=a*a+b*b
    const y=u*c-v*s;v=u*s+v*c;u=y
   }
   return {score:(re*re+im*im)/(energy*norm||1),phase:Math.atan2(im,re)}
  }
  const template=new Float64Array(2*n)
  let norm=0
  function set(d){
   norm=0
   for(let i=left;i<right;i++){
    const [a,b]=w.sample((i-d)/fs)
    template[2*i]=a;template[2*i+1]=b;norm+=a*a+b*b
   }
  }
  let d=0,f=bin*hz
  set(0)
  if(mode===1){
   let max=-1
   for(let k=-limit;k<=limit;k++){
    const q=fit(0,k*hz).score
    if(q>max){max=q;f=k*hz}
   }
  }
  // For a single ramp the ambiguity ridge is f - slope * delay.
  const slope=mode===2?w.B/T*1e6/fs:0
  for(let h=hz/2;h>2;h/=2){
   f+=h*refine(fit(d,f-h).score,fit(d,f).score,fit(d,f+h).score)
   if(mode===1||mode===2||h<hz/128)continue
   const step=Math.max(.005,Math.min(.5,h/hz))
   const scores=[-step,0,step].map(a=>{set(d+a);return fit(d+a,f).score})
   d+=step*refine(...scores);set(d)
  }
  const result=fit(d,f)
  Object.assign(result,{delay:mode===1?null:(lag+d)/fs,cfo:f,beat:f-slope*lag})
  if(!plots)return result
  match(Math.round(f/hz))
  result.response=Array.from({length:end+1},(_,i)=>Math.sqrt(power(buf,i)))
  const D=new Float64Array(2*N)
  for(let i=0;i<n;i++){
   const j=2*(i+lag),k=2*i
   D[k]=x[j]*ref[k]+x[j+1]*ref[k+1];D[k+1]=x[j+1]*ref[k]-x[j]*ref[k+1]
  }
  fft(D)
  const m=Math.ceil(500000/hz)
  result.span=m*hz/1000
  result.spectrum=Array.from({length:2*m+1},(_,i)=>Math.sqrt(power(D,(N+i-m)%N)))
  return result
 }
 // ZSDR C5 input words use positive Q, unlike C3 RX capture words.
 function packC5(w){
  if(![40,80].includes(w.fs)||w.n>16383)throw Error('C5 replay needs 40 or 80 MS/s and at most 16,383 samples')
  const data=new DataView(new ArrayBuffer(4*w.n))
  const scale=511/Math.max(1,...w.ref.map(Math.abs))
  const bits=x=>Math.round(x*scale)&1023
  for(let i=0;i<w.n;i++)data.setUint32(4*i,bits(w.ref[2*i])|(bits(w.ref[2*i+1])<<10),true)
  return data.buffer
 }
 function motionFrequency(mode){
  const d=[40,20,20,10,20][mode],bracket=mode===2||mode===4
  return Array.from({length:1280},(_,i)=>{
   const t=(i+.5)/16
   if(bracket&&(t<20||t>=60))return 1.25
   const j=Math.floor(t/d)-Number(bracket)
   return (j%2?-1:1)*10*((t%d)/d-.5)
  })
 }
 return {make,simulate,analyze,modes,packC5,motionFrequency}
})()
if(typeof module!=='undefined')module.exports=Lab
