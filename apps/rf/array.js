// Complex samples are pairs [I,Q]. Angles are measured from broadside.
const pi=Math.PI, rad=pi/180, sin=Math.sin, cos=Math.cos, hypot=Math.hypot
const seq=(n,fn)=>Array.from({length:n},(_,i)=>fn(i))
const ph=(x,a=1)=>[a*cos(x),a*sin(x)],add=([a,b],[c,d])=>[a+c,b+d],mul=([a,b],[c,d])=>[a*c-b*d,a*d+b*c]
const amp=z=>hypot(...z),arg=z=>Math.atan2(z[1],z[0])/rad,db=x=>20*Math.log10(Math.max(1e-8,x))
function dot(x,y){let s=0,t=0;for(let i=0;i<x.length;i++){s+=x[i][0]*y[i][0]+x[i][1]*y[i][1];t+=x[i][0]*y[i][1]-x[i][1]*y[i][0]}return [s,t]}
const mean=a=>a.reduce((s,x)=>s+x,0)/a.length
const clamp=(x,a=0,b=1)=>Math.max(a,Math.min(x,b))
const peak=a=>a.indexOf(Math.max(...a))
const norm=a=>{const m=Math.max(...a);return a.map(x=>x-m)}
function coords(c){
 const [w,h]=c.layout.split('x').map(Number)
 return seq(w*h,i=>[(i%w-(w-1)/2)*c.spacing,(Math.floor(i/w)-(h-1)/2)*c.spacing])
}
function steering(xy,angle,elevation=0){
 const u=sin(angle*rad)*cos(elevation*rad),v=sin(elevation*rad)
 return xy.map(([x,y])=>ph(2*pi*(x*u+y*v)))
}
function model(c,t){
 const xy=coords(c),A=steering(xy,c.a,c.el),B=steering(xy,c.b,-c.el)
 let seed=(Math.floor(t*8)+1)*4247
 function rand(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
 return xy.map((_,j)=>seq(64,k=>{
  const offset=(k-32)*c.bw/64*.001
  let z=mul(A[j],ph(2*pi*(t*.32-offset*c.da)))
  if(c.sources===2)z=add(z,mul(B[j],ph(-2*pi*(t*.47+offset*c.db),.75)))
  return add(z,ph(rand()*2*pi,Math.sqrt(-Math.log(1-rand()))*10**(-c.snr/20)))
 }))
}
function subspace(H,count){
 const n=H.length
 const R=H.map((a,i)=>H.map((b,j)=>dot(b,a)))
 const Q=[]
 for(let k=0;k<count;k++){
  let v=seq(n,i=>ph((i+1)*(k+1)*1.356))
  for(let it=0;it<10;it++){
   let w=R.map(row=>{let s=0,t=0;for(let j=0;j<n;j++){const [x,y]=row[j],[a,b]=v[j];s+=x*a-y*b;t+=x*b+y*a}return [s,t]})
   for(const q of Q){
    const d=dot(q,w)
    w=w.map(([a,b],i)=>{const [x,y]=mul(q[i],d);return [a-x,b-y]})
   }
   const scale=Math.sqrt(dot(w,w)[0])
   if(scale<1e-10)return Q
   v=w.map(([a,b])=>[a/scale,b/scale])
  }
  Q.push(v)
 }
 return Q
}
function spectrum(H,c){
 const xy=coords(c),Q=subspace(H,c.sources)
 return norm(seq(361,i=>{
  const a=steering(xy,i/2-90)
  const p=Q.reduce((s,v)=>s+amp(dot(v,a))**2,0)
  return -10*Math.log10(Math.max(1e-8,H.length-p))
 }))
}
function maxima(s,n){
 const ids=s.map((_,i)=>i).filter(i=>s[i]>(s[i-1]??-Infinity)&&s[i]>=(s[i+1]??-Infinity)).sort((i,j)=>s[j]-s[i])
 const chosen=[]
 for(const i of ids)if(chosen.length<n&&chosen.every(k=>Math.abs(k-i)>8))chosen.push(i)
 return chosen.sort((a,b)=>a-b).map(i=>i/2-90)
}
// Oversampled inverse transform. A zero-padded grid does not increase resolution.
function delays(H,c){
 return H.map(row=>seq(81,i=>{
  const z=dot(seq(row.length,k=>ph(-2*pi*(k-row.length/2)*c.bw/row.length*i*.005)),row)
  return z.map(x=>x/row.length)
 }))
}
function scan(D,c){
 const xy=coords(c)
 return seq(121,i=>{
  const a=steering(xy,i*1.5-90)
  return seq(D[0].length,k=>amp(dot(a,D.map(row=>row[k])))/D.length)
 })
}
function beam(c,angle){
 const xy=coords(c),w=steering(xy,angle)
 return seq(361,i=>db(amp(dot(w,steering(xy,i/2-90)))/xy.length))
}
// Delay-and-sum power for comparison with the MUSIC pseudospectrum.
function conventional(H,c){
 const xy=coords(c)
 const R=H.map(a=>H.map(b=>dot(b,a)))
 return norm(seq(361,i=>{
  const a=steering(xy,i/2-90)
  let p=0
  for(let j=0;j<a.length;j++){
   for(let k=0;k<a.length;k++){
    const [re,im]=R[j][k]
    p+=a[j][0]*(re*a[k][0]-im*a[k][1])+a[j][1]*(re*a[k][1]+im*a[k][0])
   }
  }
  return 10*Math.log10(Math.max(1e-12,p))
 }))
}
// Radix-2 complex DFT. Positive exponent for delay, negative for Doppler.
function fft64(x,sign){
 const a=new Float64Array(64),b=new Float64Array(64)
 for(let i=0,k=0;i<64;i++){
  a[k]=x[i][0];b[k]=x[i][1]
  let m=32;while(m&&(k&m)){k^=m;m>>=1}k|=m
 }
 for(let step=2;step<=64;step*=2){
  for(let k=0;k<step/2;k++){
   const re=cos(2*pi*k/step),im=sign*sin(2*pi*k/step)
   for(let j=k;j<64;j+=step){
    const l=j+step/2,u=a[l]*re-b[l]*im,v=b[l]*re+a[l]*im
    a[l]=a[j]-u;b[l]=b[j]-v;a[j]+=u;b[j]+=v
   }
  }
 }
 return seq(64,i=>[a[i],b[i]])
}
function simulateCube(c,t){
 const dr=299.792458/(2*c.bw),dv=299.792458/c.mhz/(128*.002)
 const targets=[[c.range+sin(t*.24)*1.5,c.speed,c.a,1],[c.r2,c.v2,c.b,.72]]
 const factors=targets.map(([r,v,a,g])=>({
  fast:seq(64,k=>ph(-2*pi*k*r/(64*dr),g)),
  slow:seq(64,p=>ph(2*pi*p*v/(64*dv))),
  virtual:seq(8,j=>ph(pi*j*sin(a*rad)))
 }))
 return seq(64,p=>seq(8,j=>{
  const [a,b]=factors.map(x=>mul(x.slow[p],x.virtual[j]))
  return seq(64,k=>add(mul(a,factors[0].fast[k]),mul(b,factors[1].fast[k])))
 }))
}
function radar(c,t,recording){
 const dr=299.792458/(2*c.bw),dv=299.792458/c.mhz/(128*.002)
 const X=recording||simulateCube(c,t)
 const xy=coords({layout:'8x1',spacing:.5})
 const fast=X.map(p=>p.map(row=>fft64(row,1)))
 const D=seq(Math.min(64,Math.ceil(80/dr)+1),r=>seq(8,j=>fft64(fast.map(p=>p[j][r]),-1)))
 const look=steering(xy,c.look)
 const map=D.map(row=>seq(64,d=>{
  const v=row.map(j=>j[(d+32)%64])
  return c.filter?amp(dot(look,v))/8:Math.sqrt(dot(v,v)[0]/8)
 }))
 const ranked=[]
 for(let i=0;i<D.length;i++)for(let j=0;j<64;j++)ranked.push([i,j,map[i][j]])
 ranked.sort((a,b)=>b[2]-a[2])
 const detections=[]
 for(const [i,j,strength] of ranked){
  if(strength<1e-8||strength<ranked[0][2]*.16||detections.length===2)break
  if(detections.some(d=>Math.abs(d[0]-i)<=2&&Math.abs(d[1]-j)<=2))continue
  const v=D[i].map(row=>row[(j+32)%64])
  const s=seq(181,k=>amp(dot(steering(xy,k-90),v)))
  detections.push([i,j,peak(s)-90,strength])
 }
 return {map,dr,dv,targets:detections.map(([i,j,a,p])=>[i*dr,(j-32)*dv,a,p])}
}
