// The same windowing and signed word convention as the Python C3 analyzer.
function analyzeRaw(buffer,m){
 const raw=new DataView(buffer),n=buffer.byteLength/4,N=m.fft
 if(!Number.isInteger(n)||n<N||n>16380)throw Error('Use a canonical little-endian C3 .raw burst of '+N+'–16,380 words.')
 const x=[],y=[],iq=[];let clipped=0,square=0
 for(let j=0;j<n;j++){
  const z=raw.getUint32(4*j,true)
  const a=((z&1023)^512)-512,b=512-(((z>>>10)&1023)^512)
  x.push(a);y.push(b);square+=a*a+b*b
  if(Math.abs(a)>=511||Math.abs(b)>=511)clipped++
  if(j%Math.max(1,Math.floor(n/750))===0)iq.push([a,b])
 }
 const X=mean(x),Y=mean(y),window=seq(N,i=>.5-.5*cos(2*pi*i/(N-1))),gain=512*N*mean(window)
 const a=new Float64Array(N),b=new Float64Array(N),total=new Float64Array(N),rows=[]
 let count=0
 for(let start=0;start+N<=n;start+=N/2){
  for(let i=0,k=0;i<N;i++){
   a[k]=window[i]*(x[start+i]-X);b[k]=window[i]*(y[start+i]-Y)
   let mask=N>>1;while(mask&&(k&mask)){k^=mask;mask>>=1}k|=mask
  }
  for(let step=2;step<=N;step*=2){
   for(let j=0;j<N;j+=step)for(let k=0;k<step/2;k++){
    const u=j+k,v=u+step/2,p=-2*pi*k/step
    const re=a[v]*cos(p)-b[v]*sin(p),im=b[v]*cos(p)+a[v]*sin(p)
    a[v]=a[u]-re;b[v]=b[u]-im;a[u]+=re;b[u]+=im
   }
  }
  for(let i=0;i<N;i++)total[(i+N/2)%N]+=a[i]**2+b[i]**2
  count++
  if(count===m.averages||start+N*1.5>n){
   rows.push(...total.map(v=>Math.floor(255*clamp(1+db(Math.sqrt(v/count)/gain)/100))))
   count=0;total.fill(0)
  }
 }
 return {rows:rows.length/N,bins:N,values:rows,captures:1,span_s:n/(m.rate_msps*1e6),f_mhz:[-m.rate_msps/2,m.rate_msps/2],latest:{rate:m.rate_msps,clipped,rms:Math.sqrt(square/n).toFixed(1),iq}}
}
function waterfall(w,floor,span,hold){
 const canvas=$('water'),{w:W,h:H,g,text}=frame(canvas),L=12,T=10
 if(!w?.rows){text('Waiting for a burst',W/2,H/2);return}
 const N=w.bins,R=w.rows,vals=w.values||Uint8Array.from(atob(w.rows_b64),s=>s.charCodeAt(0))
 const t=document.createElement('canvas');t.width=N;t.height=R
 const ctx=t.getContext('2d'),im=ctx.createImageData(N,R),top=new Float64Array(N).fill(-100)
 const lut=seq(256,i=>[...colors[Math.round(clamp((i*100/255-100-floor)/span)*255)],255])
 for(let i=0;i<vals.length;i++){
  im.data.set(lut[vals[i]],i*4);top[i%N]=Math.max(top[i%N],vals[i]*100/255-100)
 }
 ctx.putImageData(im,0,0)
 g.imageSmoothingEnabled=false;g.drawImage(t,L,T,W-L*2,H-42)
 const [x0,x1]=w.f_mhz
 for(let i=0;i<=4;i++)text((x0+(x1-x0)*i/4).toFixed(1),L+(W-L*2)*i/4,H-16,gray,i===0?'left':i===4?'right':'center',10)
 const s=seq(N,i=>vals[(R-1)*N+i]*100/255-100),p=peak(s)
 $('peak').textContent=(x0+(x1-x0)*p/N).toFixed(3)+' MHz  /  '+s[p].toFixed(1)+' dBFS'
 $('colorbar').textContent=floor+' … '+(floor+span)+' dBFS'
 canvas.onpointermove=e=>{
  const i=clamp(Math.floor((e.offsetX-L)*N/(W-2*L)),0,N-1)
  const r=clamp(Math.floor((e.offsetY-T)*R/(H-42)),0,R-1)
  $('cursor').textContent='Row '+(r+1)+' · '+(x0+(x1-x0)*i/N).toFixed(3)+' MHz · '+(vals[r*N+i]*100/255-100).toFixed(1)+' dBFS'
 }
 canvas.onpointerleave=()=>{$('cursor').textContent='Newest row at bottom'}
 lines(frame($('spec')),hold?[s,Array.from(top)]:[s],floor,floor+span,x0,x1-(x1-x0)/N,'',true)
 if(w.latest)constellation($('iq'),w.latest.iq)
}
async function receiver(){
 let m={mode:'watch',repeat:0,rate_msps:40,averages:8,interval_s:1,fft:256,wire:'CAP',gain:-1,center_mhz:0,port:'',run:false},hw={ports:[]}
 if(online){
  try{[m,hw]=await Promise.all([request('measure'),request('hardware')])}
  catch(e){toast(e.message);return}
 }
 if(page!=='rx')return
 const target=$('content')
 target.innerHTML=`<div class="spread"><h3 id="state">Raw IQ</h3><span class="mono" id="count"></span></div><p id="status" class="quiet"></p>
 <div id="measure" class="form">
 ${select('mode','Waterfall',[['watch','Scrolling'],['burst','Latest burst']],m.mode)}
 ${select('rate_msps','Rate · MS/s',[16,40,80],m.rate_msps)}
 ${select('averages','FFT averaging',[1,8,32],m.averages)}
 ${select('fft','Host FFT bins',[256,512,1024,2048],m.fft)}
 ${select('repeat','Repeat captures',[[0,'Until stopped'],5,10,20,40],m.repeat===1?0:m.repeat,!online)}
 ${select('interval_s','Interval',[[0,'USB only'],[1,'1 s'],[5,'5 s'],[30,'30 s']],m.interval_s,!online)}
 </div>
 <div class="actions" id="captureButtons">
 ${online?btn('once','Single burst','rx','solid')+btn('run','Start repeat','play'):''}
 ${btn('loadRaw','Open raw IQ','folder')}<input hidden type="file" id="rawFile" accept=".raw">
 <button id="backRx" hidden>Return to receiver</button><a id="raw" hidden download href="/api/latest.raw">Download raw IQ ↓</a></div>
 <p id="limits" class="quiet"></p>
 <details ${online?'':'hidden'}><summary>Receiver settings</summary><div id="extra" class="form">
 ${select('port','Serial receiver',[['','First USB modem'],...hw.ports],m.port)}
 ${select('center_mhz','Center frequency',[[0,'Leave unchanged'],...seq(13,i=>[2412+i*5,(2412+i*5)+' MHz'])],m.center_mhz)}
 ${select('gain','Gain index',[[-1,'Leave unchanged'],...seq(80,i=>i)],m.gain)}
 ${select('wire','Burst format',[['CAP','Raw words'],['CAP20','Packed 10-bit'],['CAP16','Signed 8-bit']],m.wire)}</div></details>
 <div class="spread wfTitle"><h3>Waterfall</h3><div class="actions">${btn('pauseRx','Pause display','pause')}${btn('clearRx','Clear view','reset')}</div></div>
 <div class="spread foot"><span class="mono" id="cursor">Newest row at bottom</span><span class="mono" id="colorbar"></span></div><canvas id="water"></canvas>
 <div class="spread foot"><span id="age"></span><span id="peak" class="mono"></span></div>
 <div class="form" id="display">${select('floor','Floor · dBFS',[-100,-90,-80,-70,-60],-100)}${select('range','Range · dB',[20,40,60,80,100],100)}${select('hold','Spectrum',['Latest','Peak hold'])}${btn('auto','Auto scale','reset')}</div>
 ${charts()}<div id="rxmetrics"></div><details ${online?'':'hidden'}><summary>Build log</summary><pre id="log"></pre></details>`
 let busy=false,frozen=false,last=null,local=null,cleared=0,writing=false
 const ctl=name=>target.querySelector('[name="'+name+'"]')
 const settings=()=>Object.fromEntries([...target.querySelectorAll('#measure select,#extra select')].map(e=>[e.name,['port','mode','wire'].includes(e.name)?e.value:+e.value]))
 function limits(){
  $('limits').textContent=(16.38/+ctl('rate_msps').value).toFixed(3)+' ms per 16,380-sample buffer. USB transfers leave gaps between captures. '+(online?'Use ESP-SDR receive firmware.':'Start live_dashboard.py to capture over USB.')
 }
 function redraw(w){
  $('backRx').hidden=!online||!local
  last=w
  const z=w?.latest
  $('count').textContent=(w?.captures||0)+(w?.captures===1?' burst':' bursts')
  $('age').textContent=(w?.rows||0)+(w?.rows===1?' row · ':' rows · ')+((w?.span_s||0)*1000).toFixed(2)+' ms · Offset MHz'
  $('raw').hidden=!online||!z||!!local
  $('peak').textContent='';$('colorbar').textContent=''
  if(!w?.rows){frame($('iq'));frame($('spec'))}
  waterfall(w,+ctl('floor').value,+ctl('range').value,ctl('hold').value==='Peak hold')
  $('rxmetrics').innerHTML=z?table(['Rate','RMS counts','Clipping','Source'],[[z.rate+' MS/s',z.rms,z.clipped,local?'Local file':new Date(z.stamp*1000).toLocaleString()]]):''
 }
 function state(){
  if(!online)return
  $('run').innerHTML=icon(m.run?'pause':'play')+(m.run?'Stop capture':'Start repeat')
  $('run').title=$('run').ariaLabel=m.run?'Stop capture':'Start repeat'
  $('once').disabled=m.run||writing
  $('loadRaw').disabled=m.run||writing
  target.querySelectorAll('#measure select,#extra select').forEach(el=>el.disabled=m.run||writing)
 }
 async function tick(){
  if(page!=='rx'||busy||writing||!online||$('content')!==target)return
  busy=true
  try{
   const [s,w,actual]=await Promise.all(['status','waterfall','measure'].map(k=>request(k)))
   if($('content')!==target||writing)return
   m=actual;state()
   if(local&&!m.run)return
   if(m.run)local=null
   $('state').textContent=(s.state||'Waiting')+' · '+(s.port||'C3')
   $('status').textContent=s.detail||'';$('log').textContent=s.log||'No build log yet.'
   if(!frozen){
    if(w.last_ns&&cleared){
     const idx=w.row_ns.findIndex(x=>x>cleared)
     if(idx===-1)return
     w.rows-=idx;w.rows_b64=btoa(atob(w.rows_b64).slice(idx*w.bins))
    }
    redraw(w)
   }
  }catch(e){if($('content')===target)$('state').textContent=e.message}
  finally{busy=false}
 }
 async function update(run,once=false){
  if(writing)return
  writing=true;state()
  try{
   m=await request('measure',{...settings(),repeat:once?1:+ctl('repeat').value,run})
   if(run){local=null;frozen=false;$('pauseRx').textContent='Pause display'}
  }catch(e){toast(e.message)}
  finally{writing=false;state();await tick()}
 }
 function rerender(){
  limits()
  if(local)redraw(analyzeRaw(local,settings()))
  else if(online)update(false)
 }
 $('measure').onchange=rerender;$('extra').onchange=rerender
 $('display').onchange=()=>redraw(last)
 $('clearRx').onclick=()=>{cleared=last?.last_ns||Date.now()*1e6;redraw(null);$('cursor').textContent='Display cleared · files retained'}
 $('pauseRx').onclick=()=>{frozen=!frozen;$('pauseRx').innerHTML=icon(frozen?'play':'pause')+(frozen?'Resume display':'Pause display');if(!frozen){if(local)rerender();else tick()}}
 $('auto').onclick=()=>{
  if(!last?.rows){toast('Load or capture a burst first.');return}
  const a=last.values||Uint8Array.from(atob(last.rows_b64),s=>s.charCodeAt(0))
  let max=0;for(const x of a)max=Math.max(max,x)
  ctl('floor').value='-100';ctl('range').value=String(clamp(Math.ceil((max/2.55+2)/20)*20,20,100));redraw(last)
 }
 $('backRx').onclick=()=>{local=null;frozen=false;cleared=0;$('pauseRx').textContent='Pause display';setSourceLabel('Local receiver');update(false)}
 $('loadRaw').onclick=()=>$('rawFile').click()
 $('rawFile').onchange=async()=>{
  const f=$('rawFile').files[0];if(!f)return
  try{
   if(f.size>65520)throw Error('Choose a single C3 burst, up to 16,380 words.')
   const data=await f.arrayBuffer(),w=analyzeRaw(data,settings())
   local=data;$('state').textContent=f.name;$('status').textContent='File preview · Set the matching sample rate below.'
   setSourceLabel('Raw IQ file');redraw(w)
  }catch(e){toast(e.message)}
  $('rawFile').value=''
 }
 if(online){
  $('run').onclick=()=>{setSourceLabel('Local receiver');update(!m.run)}
  $('once').onclick=()=>{setSourceLabel('Local receiver');update(true,true)}
 }else $('status').textContent='Open a canonical .raw file. Live control is available on localhost.'
 limits();state();redraw(null);await tick()
 if(online&&$('content')===target)poll=setInterval(tick,1000)
}
