const L=require('./chirp.js')
const count=Number(process.argv[2]||100)
const rand=seed=>()=>((seed=Math.imul(seed,1664525)+1013904223>>>0)/4294967296)
const wrap=x=>Math.atan2(Math.sin(x),Math.cos(x))
const rms=a=>Math.sqrt(a.reduce((s,x)=>s+x*x,0)/a.length)
const rows=[],bw=Number(process.argv[3]||10)
for(const fs of (bw===40?[80]:bw===20?[40,80]:[40,16,80]))for(let mode=0;mode<5;mode++){
 const w=L.make(mode,fs,bw)
 for(const echo of [0,.25]){
  const random=rand(2412),t=[],p=[],f=[]
  for(let i=0;i<count;i++){
   const estimates=[0,1].map(j=>{
    const delay=1+2*random(),phase=(random()-.5)*2*Math.PI,cfo=2e5*(random()-.5)
    const opt={delay,phase,cfo,echo,ppm:20*random()-10,echoDelay:.025+.085*random(),echoPhase:6.283185307*random()}
    const e=L.analyze(w,L.simulate(w,opt,rand(84521+2*i+j)))
    const actual=mode===1?phase-2*Math.PI*(1.25+cfo/1e6)*delay:phase
    return [(e.delay-delay)*1000,e.phase-actual,e.cfo-cfo]
   })
   const [a,b]=estimates
   t.push(b[0]-a[0]);p.push(wrap(b[1]-a[1])*180/Math.PI);f.push(b[2]-a[2])
  }
  rows.push({fs,mode,echo,lag_ns:mode===1?null:rms(t),phase_deg:rms(p),cfo_hz:rms(f)})
  console.error(fs,mode,echo,mode===1?'-':rms(t).toFixed(3),rms(p).toFixed(3))
 }
}
console.log(JSON.stringify({count,bw,modes:L.modes,rows},null,2))
