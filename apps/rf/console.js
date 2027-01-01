'use strict'
const $=id=>document.getElementById(id)
const icons={chirp:'M2 19L7 5L17 19L22 5',
 music:'M2 19h20M3 16a9 9 0 0 1 18 0M12 16l5-8M7 16a5 5 0 0 1 10 0',
 radar:'M12 12 20 4 M16 3a10 10 0 1 0 5 5M14 7a5 5 0 1 0 3 3 M12 11v2',
 delay:'M3 3v18h18M7 15h2m3-4h3m2-4h2M6 9h1m8 7h3',
 camera:'M3 6h5l2-3h4l2 3h5v14H3z M16 13a4 4 0 1 1-8 0 4 4 0 1 1 8 0',
 beam:'M3 20h18M12 17l-2-12 8 2zM5 8l4 9m7-1 5-6',
 phases:'M12 2a10 10 0 1 0 .1 0 M12 12l5-5M12 2v3M2 12h3m7 7v3m7-10h3',
 csi:'M3 16V9m4 10V5m5 17V2m5 16V6m4 9V9',
 time:'M2 13h4l3-9 5 16 3-10 2 3h3',
 toa:'M12 5a8 8 0 1 0 .01 0M9 2h6m-3 3V2m7 5 2-2m-9 4v5l3 2',
 download:'M12 3v12m-5-5 5 5 5-5M4 15v6h16v-6',
 play:'M6 4v16l13-8z',pause:'M8 5v14M16 5v14',expand:'M3 9V3h6m6 0h6v6m0 6v6h-6m-6 0H3v-6',
 reset:'M4 10a8 8 0 1 1 2 8M4 4v6h6',close:'M5 5l14 14M19 5 5 19',
 down:'M6 9l6 6 6-6',list:'M3 5h18M3 12h18M3 19h18',info:'M12 2a10 10 0 1 0 .1 0M12 11v6M12 7v.5',
 folder:'M3 5h7l2 3h9v12H3z',arrow:'M5 19 19 5M7 5h12v12',upload:'M12 16V3L7 8m5-5 5 5M4 15v6h16v-6',
 rx:'M3 7a10 10 0 0 1 18 0M6 11a7 7 0 0 1 12 0m-9 4a3 3 0 0 1 6 0m-3 3v3'}
const icon=k=>`<svg viewBox="0 0 24 24" aria-hidden="true"><path d="${icons[k]}"/></svg>`
const btn=(id,label,sym,css='')=>`<button class="btn ${css}" id="${id}" title="${label}" aria-label="${label}">${sym?icon(sym):''}${css==='square'?'':label}</button>`
const titles={chirp:'Chirp Lab',tomo:'3D reconstructions',music:'Spatial spectrum',radar:'MIMO radar',delay:'Azimuth–delay',camera:'Camera overlay',beam:'TX beamforming',phases:'Antenna phases',csi:'Instantaneous CSI',time:'Phase history',toa:'Time of arrival',rx:'C3 receiver',sessions:'Sessions',docs:'Reference'}
const help={
 music:'MUSIC separates the signal and noise subspaces of the receive covariance across subcarriers. Peaks indicate estimated azimuths. This scan assumes a uniform planar grid and zero elevation. Close sources and correlated paths may merge.',
 radar:'Two transmitters and four receivers form eight virtual elements. A 64-point inverse transform across tones gives delay, followed by a 64-point Doppler FFT at 2 ms pulse intervals. A spatial scan estimates direction at the strongest separated peaks. This assumes uniformly sampled, phase-aligned channels and monostatic range. No radio commands are sent.',
 delay:'Inverse frequency transform followed by a horizontal steering scan. The delay axis is relative to the channel reference. The 5 ns display grid interpolates the response. Resolution is limited by bandwidth.',
 camera:'Projects a two-dimensional array scan onto a local camera preview. Color shows relative power or the strongest delay tap. Adjust the horizontal field of view to match your lens and align the array broadside to the optical axis. Video stays on this device. The RF source is independent of the camera.',
 beam:'Independent complex weights steer two modeled waveforms. The traces show individual array factors. Export the per-element weights to inspect the steering plan. No commands are transmitted to hardware.',
 phases:'Each dial is the complex phase of one antenna at the selected subcarrier. Setting an antenna reference subtracts its phase at the same instant.',
 csi:'Each trace represents a receive element across the frequency bins. CSI means channel state information. Power is relative to the maximum across the array. Phase is wrapped to ±180°.',
 time:'History of coherent complex phase over a selected group of subcarriers. Wraps at ±180°. A reference can remove phase common to all channels.',
 toa:'The strongest inverse-transform tap at each antenna gives the displayed relative arrival time. Packet timestamps in a CSI import provide the time origin when supplied. Multipath, clock offsets and finite bandwidth affect this estimate.'}
const groups=[['Sensing',['chirp','music','radar','delay','camera']],['Array',['beam','phases']],['Channel',['csi','time','toa']]]
const tools=Object.keys(help)
const defaults={layout:'4x2',mhz:2412,bw:20,a:-26,b:38,el:0,snr:24,sources:2,spacing:.5,da:45,db:148,span:40,tone:32,ref:-1,width:1,metric:'Power',range:22,r2:54,speed:1.75,v2:-2,filter:0,look:0,fov:78,mode:'Power',wave1:'Pilot',wave2:'Chirp'}
let cube=null,showEnvelope=true,bridge=false,bridgeBusy=false,simSettings=null
let c={...defaults},page='',running=true,time=0,previous=performance.now(),lastDraw=0,history=[],tracks=[],info=null,hover=null,stream=null,source=null,seedConfig=null
const online=document.body.dataset.live==='true'
const embedded=JSON.parse($('c3-session').textContent.split('<!-- C3_SESSION -->')[1])
let session=embedded,rotation=null
const safe=x=>String(x??'—').replace(/[<>&"']/g,k=>'&#'+k.charCodeAt(0)+';')
let noticeTimer
function toast(message){$('notice').hidden=false;$('notice').textContent=message;clearTimeout(noticeTimer);noticeTimer=setTimeout(()=>$('notice').hidden=true,4500)}
function modal(title,html){
 $('dialog').innerHTML=`<div class="spread"><h2>${safe(title)}</h2>${btn('close','Close','close','square')}</div>${html}`
 $('close').onclick=()=>$('dialog').close()
 if(!$('dialog').open)$('dialog').showModal()
}
$('dialog').onclick=e=>{if(e.target===$('dialog'))$('dialog').close()}
const nav=groups.map(([group,items])=>`<div><span class="cap">${group}</span>${items.map(k=>`<button data-go="${k}">${icon(k)}${titles[k]}</button>`).join('')}</div>`).join('')
$('side').innerHTML=nav+`<div><span class="cap">Imaging</span><button data-go="tomo">${icon("folder")}3D reconstructions</button></div><footer><button data-go="docs">${icon('info')}Field guide</button><div class="mono">RF LAB &nbsp; / &nbsp; V.01</div></footer>`
function go(k){$('dialog').close();if(location.hash==='#'+k)route();else location.hash=k}
document.addEventListener('click',e=>{const el=e.target.closest('[data-go]');if(el)go(el.dataset.go)})
function save(name,blob){const url=URL.createObjectURL(blob),a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),4000)}
const json=(name,data)=>save(name+'.json',new Blob([JSON.stringify(data)],{type:'application/json'}))
function table(cols,rows){return `<div class="scroll"><table><thead><tr>${cols.map(k=>'<th>'+safe(k)+'</th>').join('')}</tr></thead><tbody>${rows.map(a=>'<tr>'+a.map(v=>'<td>'+safe(v)+'</td>').join('')+'</tr>').join('')}</tbody></table></div>`}
function select(key,label,items,val=c[key],disabled=false){
 return `<label>${label}<select name="${key}" ${disabled?'disabled':''}>${items.map(item=>{const [v,s]=Array.isArray(item)?item:[item,item];return `<option value="${safe(v)}" ${v==val?'selected':''}>${safe(s)}</option>`}).join('')}</select></label>`
}
const range=(key,label,min,max,unit='',step=1)=>`<label><output id="out-${key}">${c[key]}${unit}</output>${label}<input type="range" name="${key}" aria-label="${label}" min="${min}" max="${max}" step="${step}" value="${c[key]}" data-unit="${unit}" style="--pc:${100*(c[key]-min)/(max-min)}%"></label>`
const layouts=[['4x2','4 × 2  ·  8 elements'],['4x1','4 × 1  ·  4 elements'],['8x1','8 × 1  ·  8 elements'],['6x4','6 × 4  ·  24 elements'],['8x4','8 × 4  ·  32 elements']]
const channels=[2412,2437,2462].map((x,i)=>[x,'Ch '+[1,6,11][i]+'   /   '+x+' MHz'])
function config(){
 const n=coords(c).length,sz=source?.frames[0][0].length||64
 const geo=usingCSI()?'':select('layout','Antenna array',layouts)
 const ref=select('ref','Phase reference',[[-1,'Absolute'],...seq(n,i=>[i,'RX '+(i+1)])])
 const count=select('sources','Signal sources',[[1,'One source'],[2,'Two sources']])
 const angles=usingCSI()?'':range('a','Source A',-80,80,'°')+(c.sources===2?range('b','Source B',-80,80,'°'):'')
 const bw=select('bw','Bandwidth',[10,20,40,80].map(x=>[x,x+' MHz']))
 const tone=range('tone','Subcarrier',0,sz-1)
 const spacing=range('spacing','Element spacing',.25,1,' λ',.05)
 let body=''
 switch(page){
 case 'music':body=geo+count+'<hr>'+angles+(source?range('span','Display range',10,60,' dB'):range('snr','Signal to noise',5,45,' dB')+spacing);break
 case 'radar':body=(cube?btn('simRadar','Use simulated cube','radar'):bw+range('range','Range A',5,75,' m')+range('speed','Velocity A',-4,4,' m/s',.25)+range('a','Azimuth A',-80,80,'°'))+select('filter','Receive beam',[[0,'All directions'],[1,'Steered']])+range('look','Look angle',-80,80,'°');break
 case 'delay':body=geo+angles+(source?'':bw+range('db','Path B delay',0,380,' ns'))+range('span','Display range',10,55,' dB');break
 case 'camera':body=btn('cam',stream?'Stop camera':'Enable camera','camera')+select('mode','RF overlay',['Power','Delay'])+range('fov','Horizontal field',35,130,'°')+angles+(source?'':range('el','Elevation A',-30,30,'°'));break
 case 'beam':body=geo+range('a','Beam A',-80,80,'°')+select('wave1','Waveform A',['Pilot','Chirp','BPSK'])+range('b','Beam B',-80,80,'°')+select('wave2','Waveform B',['Pilot','Chirp','BPSK'])+spacing;break
 case 'phases':body=geo+ref+tone+angles;break
 case 'csi':body=geo+select('metric','Display',['Power','Phase'])+(source?'':bw)+angles;break
 case 'time':body=geo+ref+tone+range('width','Averaging bins',1,Math.min(15,sz))+(source?'':range('snr','Signal to noise',5,45,' dB'));break
 case 'toa':body=geo+(source?'':bw+range('da','Path A delay',0,380,' ns')+range('db','Path B delay',0,380,' ns'))+range('span','Display range',10,55,' dB');break
 }
 $('config').innerHTML=`<div class="spread"><h3>${usingCSI()?'Playback':'Parameters'}</h3><button title="Reset parameters" aria-label="Reset parameters" id="reset">${icon('reset')}</button></div>${body}<p class="note">${usingCSI()?'Calibrated CSI import · '+source.frames.length+' frames':page==='beam'?'Preview only. No RF output.':page==='radar'?'2 TX × 4 RX · 64 pulses · 2 ms interval':page==='music'?'Drag a peak to steer its source.':'Simulated array · '+c.bw+' MHz bandwidth'}</p>`
 $('reset').onclick=()=>{c={...defaults,...(usingCSI()?seedConfig:null)};if(page==='radar'||page==='beam')c.sources=2;if(page==='radar'&&cube){c.mhz=cube.mhz;c.bw=cube.bw};clear();config();draw()}
 $('config').oninput=e=>{
  const z=e.target,k=z.name;if(!k)return
  c[k]=typeof defaults[k]==='number'?Number(z.value):z.value
  if(z.type==='range'){$('out-'+k).textContent=z.value+z.dataset.unit;z.style.setProperty('--pc',100*(z.value-z.min)/(z.max-z.min)+'%')}
  if(k==='layout')c.ref=-1
  if(['sources','layout'].includes(k))config()
  clear();draw()
 }
 if($('simRadar'))$('simRadar').onclick=()=>{cube=null;c={...defaults};route()}
 if($('cam'))$('cam').onclick=toggleCamera
}
function clear(){history=[];tracks=[];info=null}
async function toggleCamera(){
 if(stream){stopCamera();config();draw();return}
 try{
 const media=await navigator.mediaDevices.getUserMedia({video:{facingMode:'environment'},audio:false})
 if(page!=='camera'){media.getTracks().forEach(x=>x.stop());return}
 stream=media;$('video').srcObject=media;await $('video').play();config();draw()
 }catch(err){stopCamera();toast('Camera unavailable. Check permission and use localhost or HTTPS.')}
}
function stopCamera(){stream?.getTracks().forEach(x=>x.stop());stream=null;$('video').srcObject=null}
function setSourceLabel(s){$('source').innerHTML=`<i class="dot"></i>${safe(s)}${icon('down')}`}
function header(title,over,actions=''){
 return `<div class="title"><div><div class="cap">${over}</div><h1>${title}</h1></div><div class="actions">${btn('tools','Tools','list')}${actions}</div></div>`
}
function route(){
 stopCamera();clear()
 page=location.hash.slice(1)
 if(!Object.hasOwn(titles,page))page='music'
 if(['beam','radar'].includes(page)){
  if(!simSettings){simSettings=c;c={...defaults}}
  c.sources=2
 }else if(simSettings){c=simSettings;simSettings=null}
 document.title=titles[page]+' — Microwave Tomography'
 document.querySelectorAll('[data-go]').forEach(x=>{x.classList.toggle('chosen',x.dataset.go===page);x.classList.toggle('current',x.dataset.go===page||x.dataset.go==='music'&&tools.includes(page))})
 const simOnly=['beam','radar'].includes(page)
 if(page==='radar'&&cube){c.bw=cube.bw;c.mhz=cube.mhz}
 setSourceLabel(page==='radar'&&cube?'Radar file':page==='tomo'?'Field archive':page==='rx'?(online?'Local receiver':'Offline'):page==='sessions'?(rotation?(rotation.simulated?'Simulation':rotation.source==='receive-only'?'Receive only':'Rotation'):session.simulated?'Demo session':'Session'):source&&!simOnly?(bridge?'ESPARGOS':'CSI replay'):'Simulation')
 if(page==='chirp'){chirpLab();bindTools();return}
 if(!tools.includes(page)){other();bindTools();return}
 const idx=tools.indexOf(page)
 $('app').innerHTML=header(titles[page],`Array tools &nbsp; / &nbsp; 0${idx+1} — 09`,btn('freeze',running?'Pause':'Play',running?'pause':'play')+btn('export','Export','download')+btn('full','Full screen','expand','square'))+`
 <div class="board"><section class="plot" id="plot"><div class="spread"><div class="legend" id="legend"></div><span class="mono small" id="stamp"></span></div><canvas id="graph" aria-label="${titles[page]}"></canvas><div id="inspect" hidden></div><div class="spread mono small"><span id="axis"></span><span id="reading"></span></div></section><section id="config" class="inspector"></section></div>
 <div class="stats">${seq(3,i=>`<div><span id="label${i}" class="cap"></span><b id="num${i}"></b><canvas id="spark${i}"></canvas></div>`).join('')}</div>
 <div class="spread foot"><span id="detail"></span><button id="explain">${icon('info')}How it works</button></div><div id="more"></div>`
 bindTools()
 $('freeze').onclick=()=>{running=!running;$('freeze').innerHTML=icon(running?'pause':'play')+(running?'Pause':'Play');$('freeze').setAttribute('aria-label',running?'Pause':'Play');$('freeze').title=running?'Pause':'Play';draw()}
 $('full').onclick=async()=>{try{if(document.fullscreenElement)await document.exitFullscreen();else await $('plot').requestFullscreen()}catch{toast('Full screen not supported in this browser')}}
 $('explain').onclick=()=>modal(titles[page],'<p>'+help[page]+'</p><p class="quiet">'+(cube&&page==='radar'?'Imported radar cube.':simOnly?'Simulation only.':source?'Imported CSI.':'Generated from two plane waves with adjustable noise. No USB input.')+'</p>')
 $('export').onclick=exportPlot
 const graph=$('graph')
 graph.onpointermove=e=>{const box=$('inspect')
  if(graph.hasPointerCapture(e.pointerId)&&graph.dataset.drag){
   const a=clamp(Math.round(Math.atan2(e.offsetX-graph.clientWidth/2,graph.clientHeight-27-e.offsetY)/rad),-80,80)
   const slider=$('config').querySelector('[name="'+graph.dataset.drag+'"]')
   if(slider){slider.value=a;slider.dispatchEvent(new Event('input',{bubbles:true}))}
   return
  }
  if(!hover)return
  box.hidden=false;box.textContent=hover(e.offsetX,e.offsetY);box.style.top=graph.offsetTop+e.offsetY-26+'px';box.style.left=clamp(e.offsetX+12,0,Math.max(0,graph.clientWidth-box.offsetWidth))+'px'
 }
 graph.onpointerleave=()=>{$('inspect').hidden=true}
 graph.onpointerdown=e=>{
  if(!['music','beam'].includes(page)||usingCSI())return
  const a=Math.atan2(e.offsetX-graph.clientWidth/2,graph.clientHeight-27-e.offsetY)/rad
  graph.dataset.drag=c.sources===1||Math.abs(c.a-a)<Math.abs(c.b-a)?'a':'b'
  graph.setPointerCapture(e.pointerId)
 }
 config();draw()
}
const usingCSI=()=>source&&!['beam','radar'].includes(page)
function bindTools(){$('tools').onclick=()=>modal('Array tools','<aside>'+$('side').innerHTML+'</aside>')}
function exportPlot(){
 modal('Export view',(page==='radar'?btn('saveCube','Save radar IQ cube','download'):'')+btn('png','Save plot as PNG','download')+btn('values','Save analysis as JSON','download')+(info?.H?btn('frame','Save CSI frame','download'):''))
 if($('saveCube'))$('saveCube').onclick=()=>{json('radar-cube',cube||{format:'MICROWAVE_RADAR_1',mhz:c.mhz,bw:c.bw,samples:simulateCube(c,time)});$('dialog').close()}
 $('png').onclick=()=>{const a=$('graph'),b=document.createElement('canvas');b.width=a.width;b.height=a.height;const g=b.getContext('2d');g.fillStyle='#111';g.fillRect(0,0,b.width,b.height);g.drawImage(a,0,0);b.toBlob(x=>save(page+'.png',x));$('dialog').close()}
 $('values').onclick=()=>{json(page,{tool:page,origin:cube&&page==='radar'?'radar file':usingCSI()?'CSI':'simulation',parameters:c,...info});$('dialog').close()}
 if($('frame'))$('frame').onclick=()=>{json('array-frame',{format:'SAWAIZ_CSI_1',layout:c.layout,spacing:c.spacing,mhz:c.mhz,bw:c.bw,frames:[info.H]});$('dialog').close()}
}
function draw(){
 if(!$('graph'))return
 const origin=page==='radar'&&cube?'Radar file':usingCSI()?(bridge?'ESPARGOS':'Imported CSI'):'Simulation'
 const F=frame($('graph')),use=usingCSI(),idx=use?Math.floor(time*1000/(source.intervalMs||100))%source.frames.length:0
 const H=use?source.frames[idx]:model(c,time),n=H.length,K=H[0].length
 let labels=[],metrics=[],axis='',caption='',reading='',small='',detail=''
 hover=null
 info={time_s:time,H}
 const value=(k,v,u='')=>[k,v,u],trim=x=>+x.toFixed(2)
 const names=['A','B']
 const phasesAt=()=>{
  const vals=H.map(row=>arg(row.slice(c.tone,c.tone+c.width).reduce(add,[0,0])))
  return vals.map(x=>c.ref<0?x:((x-vals[c.ref]+540)%360)-180)
 }
 if(page==='music'){
  const s=spectrum(H,c),pk=maxima(s,c.sources),envelope=showEnvelope?conventional(H,c):null
  if(running){history.push(s);if(history.length>28)history.shift()}
  hover=polar(F,[s],pk,c.span,history,envelope,n)
  labels=['MUSIC'];small=use?(bridge?($('source').textContent==='CSI stale'?'Last CSI frame':'ESPARGOS · live'):'CSI replay'):c.mhz+' MHz';axis='−'+c.span+' to 0 dB';reading='0.5° steps'
  metrics=[value('Peak 01',deg(pk[0])),value('Peak 02',deg(pk[1])),value('Separation',pk.length>1?deg(pk[1]-pk[0]).replace('+',''):'—')]
  info.conventional_dB=envelope;info.spectrum_dB=s;info.peaks_deg=pk
  detail='MUSIC · '+K+' bins'+(envelope?'   /   Conventional power · −15 to 0 dB':'')
 }else if(page==='beam'){
  const curves=[beam(c,c.a),beam(c,c.b)]
  hover=polar(F,curves,[c.a,c.b],c.span,null,null,n)
  labels=['A · '+c.wave1,'B · '+c.wave2];axis='Array factor / dB';reading='Broadside 0°'
  metrics=[value('Beam A',deg(c.a)),value('Beam B',deg(c.b)),value('Elements',n)]
  const weights=[c.a,c.b].map(a=>steering(coords(c),a).map(([re,im])=>[re/n,-im/n]))
  const wave=(name,i)=>name==='Pilot'?ph(.15*i):name==='Chirp'?ph(.015*i*i):ph(pi*((i*17%23)>11?1:0))
  const iq=seq(n,j=>seq(128,i=>add(mul(weights[0][j],wave(c.wave1,i)),mul(weights[1][j],wave(c.wave2,i)))))
  info={curves_dB:curves,weights,iq}
  detail='Simulated waveforms · 128 complex samples per element in JSON'
  $('more').innerHTML=table(['Element','A phase','B phase','Amplitude / beam'],seq(n,j=>['TX '+(j+1),deg(arg(weights[0][j])),deg(arg(weights[1][j])),(1/n).toFixed(3)]))
 }else if(page==='delay'||page==='toa'||page==='camera'){
  const D=delays(H,c)
  if(page==='delay'){
   const map=scan(D,c),i=peak(map.map(row=>Math.max(...row))),k=peak(map[i])
   hover=heat(F,map,-90,90,0,400,c.span)
   labels=['Azimuth × delay'];axis='Azimuth (°) / Delay (ns)';reading='−'+c.span+' … 0 dB'
   metrics=[value('Azimuth',deg(i*1.5-90)),value('Peak delay',k*5,'ns'),value('1 / bandwidth',trim(1000/c.bw),'ns')]
   info.power=map;detail='Steered delay response · Relative power'
  }else if(page==='toa'){
   const traces=D.map(row=>row.map(amp)),max=Math.max(...traces.flat())
   const taps=traces.map(row=>peak(row)*5)
   hover=lines(F,traces.map(a=>a.map(v=>db(v/max))),-c.span,0,0,400)
   metrics=[value('First peak',Math.min(...taps),'ns'),value('Last peak',Math.max(...taps),'ns'),value('Spread',Math.max(...taps)-Math.min(...taps),'ns')]
   axis='Relative delay (ns)';reading='Relative power (dB)';labels=['RX 1','RX 2'];info.arrival_ns=taps
   detail=use&&source.timestamps_ns?'Packet epoch · '+source.timestamps_ns[idx]+' ns':'Relative packet timing · No common wall clock'
   $('more').innerHTML=table(['Antenna','Arrival (ns)','Level (dB)'],taps.map((v,i)=>['RX '+(i+1),v,trim(db(Math.max(...traces[i])/max))]))
  }else{
   const xy=coords(c),vf=2*Math.atan(Math.tan(c.fov*rad/2)*F.h/F.w)/rad
   const xdir=i=>Math.atan((i/30-1)*Math.tan(c.fov*rad/2))/rad
   const ydir=i=>Math.atan((i/17-1)*Math.tan(vf*rad/2))/rad
   const power=[],delay=[]
   for(let i=0;i<=60;i++){
    power[i]=[];delay[i]=[]
    for(let j=0;j<=34;j++){
     const a=steering(xy,xdir(i),ydir(j))
     let best=0,tap=0
     for(let k=0;k<=80;k+=2){
      let re=0,im=0
      for(let q=0;q<n;q++){const [x,y]=a[q],[u,v]=D[q][k];re+=x*u+y*v;im+=x*v-y*u}
      const level=hypot(re,im)
      if(level>best){best=level;tap=k*5}
     }
     power[i][j]=best;delay[i][j]=tap
    }
   }
   const i=peak(power.map(v=>Math.max(...v))),j=peak(power[i])
   const overlay=c.mode==='Power'?power:delay.map(row=>row.map(v=>10**((v-400)/200)))
   heat(F,overlay,-c.fov/2,c.fov/2,-vf/2,vf/2,40,$('video'))
   hover=(x,y)=>{const a=clamp(Math.round((x-44)/(F.w-71)*60),0,60),b=clamp(Math.round((1-(y-12)/(F.h-48))*34),0,34);return deg(xdir(a))+' / '+deg(ydir(b))+' / '+delay[a][b]+' ns'}
   metrics=[value('Azimuth',deg(xdir(i))),value('Elevation',deg(ydir(j))),value('Delay',delay[i][j],'ns')]
   labels=['RF '+c.mode.toLowerCase()];axis='Azimuth / Elevation (°)';reading=stream?'Camera enabled':'Camera off'
   detail='Pinhole projection · '+(c.mode==='Power'?'Relative power':'Brighter indicates later taps')+' · '+(c.layout.endsWith('x1')?'Single row cannot resolve elevation':'Align lens and array')
   Object.assign(info,{power,delay})
  }
 }else if(page==='radar'){
  const a=radar(c,time,cube?.samples)
  hover=heat(F,a.map,0,(a.map.length-1)*a.dr,-32*a.dv,31*a.dv,c.span)
  info=a;labels=['Range × Doppler'];axis='Range (m) / Radial velocity (m/s)';reading='64 pulses'
  const first=a.targets[0]
  metrics=[value('Peak range',first?trim(first[0]):'—','m'),value('Velocity',first?trim(first[1]):'—','m/s'),value('Bearing',deg(first?.[2]))]
  detail='Range bin '+trim(a.dr)+' m · Velocity bin '+trim(a.dv)+' m/s'
  $('more').innerHTML=table(['Detected peak','Range','Velocity','Direction'],a.targets.map(([x,v,r],j)=>[names[j],trim(x)+' m',trim(v)+' m/s',deg(r)]))
 }else{
  const P=phasesAt()
  if(page==='phases'){
   phases(F,H.map((row,j)=>[ph(P[j]*rad)]),0)
   labels=['Element phase'];axis='Counterclockwise from +I';reading='Bin '+c.tone
  }else if(page==='csi'){
   const max=Math.max(...H.flat().map(amp)),mag=c.metric==='Power'
   const series=H.map(row=>row.map(z=>mag?db(amp(z)/max):arg(z)))
   hover=lines(F,series,mag?-c.span:-180,mag?0:180,-c.bw/2,c.bw/2-c.bw/K)
   labels=['RX 1','RX 2'];axis='Frequency offset (MHz)';reading=mag?'Relative power (dB)':'Phase (°)'
   info.series=series
  }else{
   if(running||!history.length){history.push(P);if(history.length>100)history.shift()}
   const traces=P.map((_,j)=>history.map(v=>v[j]));hover=lines(F,traces,-180,180,1,history.length)
   labels=['RX 1','RX 2'];axis='Display frame';reading='Phase (°)';info.history=history
  }
  metrics=page==='csi'?[value('Subcarriers',K),value('Bandwidth',c.bw,'MHz'),value('Elements',n)]:[value('RX 1',deg(P[0])),value('RX 2',deg(P[1])),value('Elements',n)]
  info.phases=P;detail=page==='csi'?'All receive channels · Colors repeat after RX 8':'Phase at selected frequency bin · '+(c.ref<0?'Absolute':'Relative to RX '+(c.ref+1))
 }
 if(!$('legend').childElementCount||page==='beam'||page==='camera'){
 $('legend').innerHTML=labels.map(s=>`<span><i></i>${s}</span>`).join('')
 if(page==='music'){
  const toggle=document.createElement('button')
  toggle.innerHTML='<i></i>Conventional'
  toggle.className=showEnvelope?'':'off'
  toggle.setAttribute('aria-pressed',showEnvelope)
  toggle.onclick=()=>{showEnvelope=!showEnvelope;toggle.className=showEnvelope?'':'off';toggle.setAttribute('aria-pressed',showEnvelope);draw()}
  $('legend').append(toggle)
 }
 }
 $('stamp').textContent=small||(use?'CSI · '+(idx+1)+' / '+source.frames.length:(cube&&page==='radar'?'IQ  /  ':'SIM  /  ')+c.mhz+' MHz')
 $('axis').textContent=axis;$('reading').textContent=reading
 $('detail').textContent=detail+'   ·   '+origin
 if(running||!tracks.length){tracks.push(metrics.map(a=>parseFloat(String(a[1]).replace('−','-'))||0));if(tracks.length>48)tracks.shift()}
 metrics.forEach(([label,v,u],j)=>{
  $('label'+j).textContent=label;$('num'+j).innerHTML=safe(v)+(u?' <small>'+u+'</small>':'')
  const s=frame($('spark'+j))
  if(page==='music'&&info.spectrum_dB){
   const curve=info.spectrum_dB,center=j===2?180:((info.peaks_deg[j]??0)+90)*2
   if(j===1&&info.peaks_deg.length<2)return
   const data=j===2?curve:curve.slice(Math.max(0,center-37),center+38)
   s.path(data.map((v,i)=>[i*s.w/(data.length-1),s.h-2-(s.h-6)*clamp(1+v/c.span)]),red,1.3)
  }else{
   const data=tracks.map(a=>a[j]),min=Math.min(...data),d=Math.max(...data)-min
   if(d)s.path(data.map((v,i)=>[s.w*i/(data.length-1),s.h-3-(s.h-6)*(v-min)/d]),red,1.25)
  }
 })
}
function loop(t){
 if(running&&t-lastDraw>(page==='camera'?175:115)&&$('graph')&&!document.hidden&&!$('dialog').open){
  time+=Math.min(.5,(t-previous)/1000);lastDraw=t;previous=t;draw()
 }
 requestAnimationFrame(loop)
}
async function connectCSI(){
 try{
  const d=await request('csi')
  if(!d.frames)throw Error('No current CSI. Start apps/rf/bridge.py with your controller address.')
  loadFile(d);bridge=true;setSourceLabel('ESPARGOS')
 }catch(e){$('dialog').close();toast(e.message)}
}
setInterval(async()=>{
 if(!bridge||!running||!usingCSI()||!tools.includes(page)||bridgeBusy)return
 bridgeBusy=true
 try{
  const d=await request('csi')
  if(!bridge||!usingCSI())return
  if(!d.frames){setSourceLabel('CSI stale');return}
  if(d.bw!==source.bw||d.mhz!==source.mhz||d.layout!==source.layout||d.spacing!==source.spacing){
    bridge=false;setSourceLabel('CSI replay');toast('Array settings changed. Reconnect for new frames.');return
  }
  source=d;setSourceLabel('ESPARGOS')
 }catch{if(bridge)setSourceLabel('CSI stale')}
 finally{bridgeBusy=false}
},180)
function choose(){
 modal('Data source',`<p>Preview the array, open a saved file, or inspect a local C3 capture.</p>
 ${btn('demo','Array simulation','music')}
 ${online?btn('stream','Live ESPARGOS CSI','rx'):''}
 ${btn('open','Open session or CSI file','upload')}
 ${btn('sample','C3 sample session','folder')}
 <button class="btn" data-go="rx">${icon('rx')}C3 receiver</button>
 <p class="quiet">Use calibrated CSI for direction finding. Single-board IQ and rotation logs open in Sessions.</p>`)
 $('demo').onclick=()=>{source=seedConfig=simSettings=cube=null;bridge=false;c={...defaults};go(tools.includes(page)?page:'music')}
 $('sample').onclick=()=>{session=embedded;rotation=null;go('sessions')}
 if($('stream'))$('stream').onclick=connectCSI
 $('open').onclick=pick
}
function pick(){$('file').value='';$('file').click()}
function loadFile(data){
 if(data.format==='MICROWAVE_RADAR_1'){
  if(![10,20,40,80].includes(data.bw)||!Number.isFinite(data.mhz)||data.mhz<2000||data.mhz>2500||
   !Array.isArray(data.samples)||data.samples.length!==64||data.samples.some(p=>!Array.isArray(p)||p.length!==8||
   p.some(a=>!Array.isArray(a)||a.length!==64||a.some(z=>!Array.isArray(z)||z.length!==2||!z.every(Number.isFinite)))))throw Error('Use 64 pulses × 8 virtual channels × 64 tones × [I,Q]')
  cube=data;go('radar')
 }else if(data.format==='SAWAIZ_CSI_1'){
  const {layout,spacing,mhz,bw,frames}=data
  if(!layouts.some(([x])=>layout===x)||![spacing,mhz,bw].every(x=>Number.isFinite(x)&&x>0)||!Array.isArray(frames)||!frames.length)throw Error('Missing layout, spacing, MHz, bandwidth or frames')
  const K=frames[0][0].length,n=coords(data).length
  if(K<8||K>256||frames.some(h=>!Array.isArray(h)||h.length!==n||h.some(row=>!Array.isArray(row)||row.length!==K||row.some(z=>!Array.isArray(z)||z.length!==2||!z.every(Number.isFinite)))))throw Error('Expected frames × antennas × 8–256 bins × [I,Q]')
  if(data.intervalMs!=null&&(!Number.isFinite(data.intervalMs)||data.intervalMs<=0))throw Error('Invalid frame interval')
  bridge=false;simSettings=null;source=data;seedConfig={layout,spacing,mhz,bw,tone:Math.floor(K/2)}
  c={...defaults,...seedConfig};time=0;go('music')
 }else if(Array.isArray(data.slots)&&data.boards&&data.slots.every(s=>s&&s.captures&&Array.isArray(s.rx))){
  rotation=data;go('sessions')
 }else if(Array.isArray(data.nodes)&&data.nodes.length&&data.nodes.every(n=>n&&Array.isArray(n.spectrum?.dbfs)&&Array.isArray(n.constellation))){
  session=data;rotation=null;go('sessions')
 }else throw Error('Choose a C3 viewer.json, rotation session.json or SAWAIZ_CSI_1 file.')
}
$('file').onchange=async()=>{
 const file=$('file').files[0];if(!file)return
 try{if(file.size>50000000)throw Error('Choose a file smaller than 50 MB.');loadFile(JSON.parse(await file.text()))}
 catch(e){$('dialog').close();toast('Could not open file. '+e.message)}
}
$('source').onclick=choose
function constellation(canvas,pts){
 const F=frame(canvas),{w,h}=F
 const r=Math.max(1,...pts.slice(0,2000).flat().map(Math.abs)),scale=Math.min(w,h)*.445/r
 F.path([[0,h/2],[w,h/2]],grid);F.path([[w/2,0],[w/2,h]],grid)
 for(const [i,q] of pts.slice(0,2000))F.dot(w/2+i*scale,h/2-q*scale,1.35,red+'bb')
 F.text('I',w-14,h/2-13);F.text('Q',w/2+14,12)
}
function charts(){return '<div class="pair"><div><h3>Spectrum · dBFS / MHz</h3><canvas id="spec"></canvas></div><div><h3>I/Q constellation</h3><canvas id="iq"></canvas></div></div>'}
function displayNode(z){
 const s=z.spectrum
 lines(frame($('spec')),[s.dbfs],-110,0,s.f_mhz[0],s.f_mhz.at(-1),'',true)
 constellation($('iq'),z.constellation)
}
function showSession(){
 const content=$('content')
 $('save').onclick=()=>json('microwave-tomography-session',rotation||session)
 $('load').onclick=pick
 if(rotation){
  const r=rotation
  content.innerHTML=`<h3>${r.source==='receive-only'?(r.simulated?'Simulated receive-only pair':'Receive-only pair'):'Transmitter rotation'}</h3><p class="quiet">${Object.keys(r.boards).length} boards · ${safe(r.center_mhz)} MHz · ${safe(r.rate_msps)} MS/s · ${r.slots.filter(s=>s.ok).length} valid slots / ${r.slots.length}</p>
  ${table(['Turn','TX','RX','Phase °','CFO Hz','Magnitude','Quality','Status'],r.slots.flatMap((s,i)=>s.rx.map(k=>{const a=s.captures[k]||{};return [i+1,s.tx,k,a.phase_deg?.toFixed?.(2),a.cfo_hz?.toFixed?.(1),a.magnitude_adc?.toFixed?.(2),a.quality?.toFixed?.(3),s.ok?'Valid':s.error]})))}
  <p class="quiet">Per-receiver phase uses independent clocks. These captures cannot supply a coherent aperture without calibration.</p>`
  const pairs=r.slots.flatMap((s,i)=>s.ok?Object.entries(s.reference_pairs||{}).map(([pair,v])=>[i,s.tx,pair,v]):[])
   .filter(([i,tx,k,v])=>v&&Number.isFinite(v.suppression_db)&&[v.raw_db,v.residual_db].every(a=>Array.isArray(a)&&a.length===2*r.rate_msps+1&&a.length<=161&&a.every(Number.isFinite)))
  if(pairs.length){
   content.insertAdjacentHTML('beforeend','<section id="echoPanel" style="margin-top:24px"><h3>Reference cancellation</h3><div class="form">'+select('echoPair','Turn · TX · reference → observer',pairs.map(([i,tx,k],j)=>[j,(i+1)+' · '+tx+' · '+k[0]+' → '+k[1]]),0)+'<span id="echoValue"></span></div><canvas id="echoPlot" style="display:block;width:100%;height:265px"></canvas><div class="spread"><span style="color:#ff572e">Original</span><span>Relative lag · ns</span><span style="color:#97caff">Residual</span></div><p class="quiet">The first 12 µs of payload fit the direct signal. The plot uses the next 12 µs. A residual may include clock error, noise or reflections. Zero marks the aligned packet, not an absolute distance.</p></section>')
   const pick=content.querySelector('[name=echoPair]')
   pick.onchange=()=>{
    const v=pairs[+pick.value][3]
    $('echoValue').textContent=v.suppression_db.toFixed(2)+' dB suppression on held-out IQ'
    if(Number.isFinite(v.scalar_error_deg)&&Number.isFinite(v.corrected_error_deg))
     $('echoValue').textContent+=' · Phase error '+v.scalar_error_deg.toFixed(2)+'° → '+v.corrected_error_deg.toFixed(2)+'°'
    lines(frame($('echoPlot')),[v.raw_db,v.residual_db],-60,0,-1000,1000,' dB')
   }
   pick.onchange()
  }
  return
 }
 const x=session
 content.innerHTML=`<div class="spread"><div><h3>${safe(x.source||'Imported session')}</h3><p class="quiet">${x.nodes.length} nodes · ${x.acceptance?.pass?'Gates passed':'Check acceptance report'}</p></div>
 ${select('node','Active receiver',x.nodes.map((n,i)=>[i,n.label]),0)}</div>
 <div id="metrics"></div>${charts()}<div id="fit"></div>
 <details open><summary>Pairwise clock offsets</summary>${table(['Pair','Clock Δ ppm','Frequency Δ Hz'],(x.pairwise||[]).map(p=>[p.pair,p.delta_clock_ppm,p.delta_freq_hz]))}</details>
 <details><summary>Acceptance gates</summary>${table(['Receiver','Gate','Pass','Detail'],(x.acceptance?.gates||[]).map(g=>[g.scope,g.name,g.pass,g.detail]))}</details>
 <details><summary>TX → RX → TX observer</summary><pre>${safe(JSON.stringify(x.txrx||'No observer record',null,2))}</pre></details>`
 const sel=content.querySelector('select')
 function render(){
  const z=x.nodes[+sel.value]
  $('metrics').innerHTML=table(['Rate MS/s','Gain','SNR dB','Clipped','Peak','RMS','DC (I/Q)','Clock ppm','CFO Hz','Phase RMS °'],[[z.rate_msps,z.gain_index,z.snr_db,z.clipped_samples,z.peak,z.rms,[z.dc_i,z.dc_q].join(' / '),z.clock_ppm,z.freq_offset_hz,z.phase_rms_deg]])
  displayNode(z)
  $('fit').innerHTML=''
  if(z.phase?.deg?.length){
   const a=z.phase
   $('fit').innerHTML='<br><h3>Phase and linear fit · ° / µs</h3><canvas style="width:100%;height:220px" id="phasefit"></canvas>'
   lines(frame($('phasefit')),[a.deg,a.fit_deg],Math.floor(Math.min(...a.deg))-1,Math.ceil(Math.max(...a.deg))+1,a.t_us[0],a.t_us.at(-1))
  }
 }
 sel.onchange=render;render()
}
async function request(path,data){
 const r=await fetch('/api/'+path,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{cache:'no-store'})
 if(!r.ok)throw Error('Receiver API · '+r.status)
 return r.json()
}
let poll=null
function other(){
 const sess=page==='sessions'
 $('app').innerHTML=header(titles[page],'Microwave Tomography / '+(page==='rx'?'Receiver':sess?'Data':page==='tomo'?'Imaging':'Guide'),sess?btn('load','Open session','upload')+btn('save','Save JSON','download'):'')+'<section id="content"></section>'
 if(sess)showSession()
 else if(page==='rx')receiver()
 else if(page==='tomo'){
  const views=[['replay/change.html','Change detection'],['night1230/vector/compare.html','Vector and lower band'],['night1230/nonlinear/density.html','Nonlinear inversion'],['night1230/density.html','Transmission and reflection']]
  const prefix=online?'/maps/':'../../results/tomography/'
  $('content').innerHTML='<div class="spread">'+select('maps','Saved simulation',views,views[0][0])+'<a target="_blank" rel="noopener" id="detach">Open full viewer ↗</a></div><iframe title="Saved reconstruction" id="tomoframe"></iframe>'
  const el=$('content').querySelector('select')
  el.onchange=()=>{$('tomoframe').src=$('detach').href=prefix+el.value};el.onchange()
 }
 else{
 const links=[['ESPARGOS demo applications','https://espargos.net/'],['ESP-SDR firmware and protocol','https://github.com/ESPARGOS/esp-sdr'],['Browser SDR viewer','https://espargos.net/espsdr/app/'],['ESP-SDR installer','https://espargos.net/espsdr/app/flash.html'],['ESPARGOS calibration and SDK','https://espargos.net/docs/'],['ESPARGOS setup','https://espargos.net/setup/'],['C3 firmware project','https://github.com/sawaiz/radarTomography/tree/main/firmware/c3_iq_align']]
 $('content').innerHTML=`<h2>Array tools</h2><p class="quiet" style="max-width:680px;margin:15px 0 24px">Choose Simulation in the header to change the source. Array processing requires calibrated, phase-coherent data. A stock C3 records one channel at a time. Use Sessions for independent USB receivers.</p>
 ${tools.map(k=>`<details><summary>${titles[k]}</summary><p>${help[k]}</p><button class="btn" data-go="${k}">Open tool ${icon('arrow')}</button></details>`).join('')}
 <br><h2>Data formats</h2><p class="quiet" style="margin:15px 0">Load a viewer.json from the C3 analyzer or a rotation session.json. For coherent CSI, import SAWAIZ_CSI_1 JSON with layout, spacing in wavelengths, mhz, bw in MHz and frames indexed by time, row-major antenna, equally spaced frequency bin, then [I,Q]. Use 8–256 bins. Optional intervalMs controls playback. Export a frame from Spatial spectrum for a working example. MIMO accepts MICROWAVE_RADAR_1 JSON with mhz, bw and samples indexed as 64 pulses × 8 virtual elements × 64 tones × [I,Q]. Use 2 ms pulse spacing. TX is a simulation.</p>
 <br>${links.map(([name,url])=>`<a class="linkrow" href="${url}" target="_blank" rel="noopener">${name}${icon('arrow')}</a>`).join('')}`
 }
}
function refresh(){clearInterval(poll);route()}
window.addEventListener('hashchange',refresh)
window.addEventListener('resize',()=>{if($('graph'))draw();else if($('echoPlot'))document.querySelector('[name=echoPair]').onchange();else if(page==='sessions'&&!rotation)$('content').querySelector('select').onchange()})
window.addEventListener('pagehide',stopCamera)
refresh();requestAnimationFrame(loop)
