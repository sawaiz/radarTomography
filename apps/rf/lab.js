function chirpLab(){
 let capture=null,ref,trial,baseline=null,filename='',history=[],previous=''
 $('app').innerHTML=header('Chirp Lab','Microwave Tomography / Waveforms',btn('rawLab','Open IQ','folder')+btn('exportLab','Export reference','download'))+
 `<section id="content"><input type="file" id="labFile" hidden accept=".raw">
 <div class="form" id="labControls">
 ${select('signal','Waveform',Lab.modes.map((v,i)=>[i,v]),3)}
 ${select('rate','Rate · MS/s',[16,40,80],80)}
 ${select('sweep','Sweep · MHz',[5,10,20,40],20)}
 ${select('duration','Total · µs',[25.6,51.2,102.4],51.2)}
 ${select('noise','SNR · dB',[0,10,20,30,40],20)}
 ${select('path','Echo',[[0,'Direct only'],[.25,'25% · 65 ns'],[.5,'50% · 65 ns']],0)}
 ${select('offset','Start · ns',[1000,1512,2011,2505],2011)}
 ${select('carrier','Offset · kHz',[-90,-35,0,35,90],35)}
 ${select('rotation','Phase · °',[-90,-30,0,30,90],30)}
 </div><div class="actions">${btn('simulateLab','New trial','play','solid')}${btn('resetLab','Reset history','reset')+btn('exportC5','C5 words','download')}
 <span class="mono" id="match"></span></div>
 <p class="quiet" id="labNote"></p>
 <div class="stats" id="labStats"></div>
 <div class="pair"><div><h3 id="signalTitle"></h3><canvas id="wave"></canvas></div>
 <div><h3>Matched response · µs / dB</h3><canvas id="response"></canvas></div></div>
 <div class="pair"><div><h3>Beat spectrum · kHz / dB</h3><canvas id="beat"></canvas></div>
 <div><h3>Phase history · burst / °</h3><canvas id="stability"></canvas></div></div>
 <div id="labLog"></div>
 <h3>Timing and phase · simulation benchmark</h3>
 <p class="quiet" id="labBenchNote"></p><div id="labBench"></div>
 <section id="motionStudy"></section>
 <h3>Displacement sensitivity</h3>
 <div class="form" id="motion">
 ${select('rf','Carrier · MHz',[2412,2440,2472,5800],2440)}
 ${select('geo','Path change per mm',[[1,'One way · 1 mm'],[2,'Normal reflection · 2 mm']],1)}
 ${select('jitter','Phase change RMS · °',[.1,.3,1,3,5,10],1)}
 </div><p id="motionRead"></p>
 <p class="quiet">Assumes a calibrated, isolated path in air. The 3σ value is a noise estimate. Internal image resolution and motion in multipath require separate tests.</p><p class="quiet">Reference export is baseband JSON. No RF is transmitted. Select the matching waveform and rate before importing a full canonical C3 .raw capture. A high correlation alone cannot establish its origin.</p></section>`
 motionStudy()
 const ctrl=k=>$('labControls').querySelector('[name="'+k+'"]')
 const value=k=>+ctrl(k).value
 function render(){
  const m=value('signal'),fs=value('rate'),B=value('sweep'),duration=value('duration')
  ctrl('sweep').querySelector('[value="20"]').disabled=fs===16
  ctrl('sweep').querySelector('[value="40"]').disabled=fs!==80
  if(fs===16&&B>10)ctrl('sweep').value=10
  if(fs===40&&B>20)ctrl('sweep').value=20
  $('exportC5').disabled=fs===16;ctrl('sweep').disabled=m<2;ctrl('duration').disabled=m===0
  for(const name of ['noise','path','offset','carrier','rotation'])ctrl(name).disabled=!!capture
  ref=Lab.make(m,fs,value('sweep'),duration)
  const report=JSON.parse($('labResults')?.textContent||'[]').find(x=>x.bw===ref.B)
  $('labBenchNote').textContent=report?fs+' MS/s · '+ref.B+' MHz chirps · 100 simulated receiver pairs per scene · 20 dB SNR · 51.2 µs nominal chirps. RMSE in ns / degrees. Fixed study, independent of trial controls.':'No benchmark for this sweep. Choose 10, 20 or 40 MHz.'
  const prior={16:['4.32 / 1.29','5.96 / 4.30'],40:['1.67 / 0.99','4.15 / 4.10'],80:['0.93 / 0.96','3.91 / 4.11']}
  $('labBench').innerHTML=report?table(['Waveform','Direct','25% echo'],[
   ['Earlier full packet · different trigger model',...prior[fs]],
   ...Lab.modes.map((name,i)=>[name,...report.rows.filter(r=>r.fs===fs&&r.mode===i).map(r=>(r.lag_ns?.toFixed(3)??'—')+' / '+r.phase_deg.toFixed(3))])
  ]):''
  const opt={delay:value('offset')/1000,cfo:value('carrier')*1000,phase:value('rotation')*rad,snr:value('noise'),echo:value('path')}
  const key=JSON.stringify([m,fs,ref.B,duration,capture?null:opt])
  if(key!==previous)history=[]
  previous=key
  setSourceLabel(capture?'IQ replay':'Simulation')
  if(capture&&capture.length<2*ref.n){
   $('match').textContent='Capture too short for this reference'
   $('labStats').innerHTML=$('labLog').innerHTML=$('labNote').textContent=''
   for(const id of ['wave','response','beat','stability'])frame($(id))
   return
  }
  trial=Lab.analyze(ref,capture||Lab.simulate(ref,opt),true)
  baseline=capture?Lab.analyze(ref,Lab.simulate(ref,opt,()=>0),true):null
  const phase=trial.phase/rad
  history.push([capture?filename:'Trial '+(history.length+1),trial.delay==null?'—':(trial.delay*1000).toFixed(2),phase.toFixed(2),trial.cfo.toFixed(1),trial.score.toFixed(3)])
  if(history.length>100)history.shift()
  $('match').textContent=(capture?filename:'Synthetic IQ')+' · '+ref.n+' samples · '+(100*trial.score).toFixed(1)+'% correlation power'
  $('labNote').textContent=(m>=2&&ref.B===40?'40 MHz is exploratory. Verify usable RF bandwidth on hardware. ':'')+(trial.score<.35?'Weak match. Treat estimates as unreliable. ':'')+
   (m===1?'No timing reference. Phase is measured at sample zero.':m===2?'One slope couples delay and frequency offset. Use both slopes to separate them.':'Start is relative to the local buffer. Phase is referenced to the fitted start.')+
   ' '+(capture?'Orange shows imported IQ. Blue shows the noiseless simulation at the displayed settings. Compare phase only with a common reference.':'True settings are shown above.')+' '+(m===4?'Four alternating ramps use the phase signs + + + −.':'')
  $('labStats').innerHTML=[['Start',trial.delay==null?'—':(trial.delay*1000).toFixed(1)+' ns'],['Frequency offset',(trial.cfo/1000).toFixed(3)+' kHz'],['Phase',phase.toFixed(2)+'°']].map(([a,b])=>`<div><span class="cap">${a}</span><b>${b}</b></div>`).join('')
  $('signalTitle').textContent=m<2?'Reference I / Q · µs':'Reference sweep · µs / MHz'
  $('labLog').innerHTML=table(['Source','Start ns','Phase °','Offset Hz','Match²'],history.slice(-6).reverse())
  paint()
 }
 function paint(){
  const {mode,T,fs,B,n,freq}=ref
  const rel=y=>norm(y.map(db)).map(v=>Math.max(-60,v))
  const bounds=mode<2?3:B*.55
  const series=mode<2?[0,1].map(k=>seq(n,i=>ref.ref[2*i+k])):[freq]
  lines(frame($('wave')),series,-bounds,bounds,0,T)
  const response=[rel(trial.response)]
  if(baseline){const relBase=rel(baseline.response);response.push(response[0].map((_,i)=>relBase[i]??-60))}
  lines(frame($('response')),response,-60,0,0,(trial.response.length-1)/fs,'',true)
  const beats=[rel(trial.spectrum)]
  if(baseline){
   const b=rel(baseline.spectrum)
   beats.push(beats[0].map((_,i)=>{
    const x=(i/(beats[0].length-1)-.5)*trial.span/baseline.span+.5
    return x<0||x>1?-60:b[Math.round(x*(b.length-1))]
   }))
  }
  lines(frame($('beat')),beats,-60,0,-trial.span,trial.span,'',true)
  lines(frame($('stability')),[history.map(a=>+a[2])],-180,180,1,Math.max(2,history.length))
 }
 $('motion').onchange=()=>{
  const read=k=>+$('motion').querySelector('[name="'+k+'"]').value
  const degrees=360*read('rf')*read('geo')/299792.458
  $('motionRead').textContent=degrees.toFixed(3)+'° per mm · '+(read('jitter')/degrees).toFixed(3)+' mm RMS · '+(3*read('jitter')/degrees).toFixed(3)+' mm at 3σ'
 }
 $('motion').onchange()
 $('exportC5').onclick=()=>save('zsdr-c5-'+ref.fs+'Msps-'+ref.n+'.bin',new Blob([Lab.packC5(ref)]))
 $('labControls').onchange=render
 $('simulateLab').onclick=()=>{capture=null;render()}
 $('resetLab').onclick=()=>{history=[];$('labLog').innerHTML='';frame($('stability'))}
 $('rawLab').onclick=()=>$('labFile').click()
 $('labFile').onchange=async e=>{
  const file=e.target.files[0];if(!file)return
  e.target.value=''
  if(!file.size||file.size%4||file.size>65520)return toast('Expected up to 16,380 C3 words')
  const view=new DataView(await file.arrayBuffer())
  if(page!=='chirp')return
  capture=new Float64Array(file.size/2)
  for(let i=0;i<file.size;i+=4){
   const z=view.getUint32(i,true)
   capture[i/2]=((z&1023)^512)-512;capture[i/2+1]=512-(((z>>>10)&1023)^512)
  }
  filename=file.name;render()
 }
 $('exportLab').onclick=()=>json('baseband',{format:'MICROWAVE_IQ_1',waveform:Lab.modes[ref.mode],rate_msps:ref.fs,duration_us:ref.T,sweep_mhz:ref.mode>=2?ref.B:null,iq:seq(ref.n,i=>[ref.ref[2*i],ref.ref[2*i+1]])})
 render()
}

function motionStudy(){
 const data=JSON.parse($('motionResults')?.textContent||'null')
 if(!data)return
 const panel=$('motionStudy')
 panel.innerHTML=`<div class="spread"><h3>Chimera · motion study</h3><span class="cap">Simulated chirps / recorded noise</span></div>
 <p class="quiet">Fixed study at 2.412 GHz · 16 MS/s · 10 MHz sweep · 80 µs per burst. The first ${data.train} C3 records set the gates. The ${data.test} repeat records test them. Waveform controls above do not alter this study.</p>
 <div class="form">
 ${select('channel','Moving path',[[0,'Isolated reflection'],[.25,'25% of direct field'],[.1,'10% of direct field']],.25)}
 ${select('step','Movement · mm',data.mm.map((x,i)=>[i,x+' mm']),6)}
 ${select('gate','Stationary threshold',[[1,'3 × RMS'],[0,'95th percentile']],1)}
 ${select('stress','Residual phase',[[1,'Replay Wi-Fi error'],[0,'No added error']],1)}
 ${select('method','Inspect',data.modes.slice(0,5).map((x,i)=>[i,x]),2)}
 </div>
 <div id="motionTable"></div>
 <div class="pair"><div><h3>Detection · % versus mm</h3><canvas id="hitPlot"></canvas></div>
 <div><h3>Reference frequency · MHz versus µs</h3><canvas id="rampPlot"></canvas></div></div>
 <p id="motionDetail"></p><p class="quiet">Wi-Fi control adds motion to recorded phase errors. The independent bracket assumes both pilots bypass the moving target. The shared-path control lets pilots see the same motion and can cancel the signal. Results at zero motion are false alarms. Mixed paths average eight echo phases per recording. These are simulated steps, not calibrated range or image resolution.</p>
 <p class="quiet">One shielded USB replay at 2.437 GHz returned DAC completion. Neither receiver confirmed a chirp above the background control. All chirp curves are simulations.</p>
 <p class="quiet">Measured Wi-Fi pair prediction at 235 µs gave 2.01° and 1.93° median error. Across 350 ms gaps the errors reached 85–90°. The simulation assumes a known burst start and optionally adds the recorded Wi-Fi residual as a stress test. This can count some noise twice. The Wi-Fi control stays unchanged.</p>
 <div class="actions">${btn('downloadStudy','Save study','download')}</div>`
 const read=k=>+panel.querySelector('[name="'+k+'"]').value
 function draw(){
  const rows=data.rows.filter(r=>r.ratio===read('channel')).map(r=>!read('stress')&&r.unstressed?r.unstressed:r).map(r=>read('gate')?r.strict:r)
  const step=read('step'),mode=read('method'),chosen=rows[mode]
  $('motionTable').innerHTML=table(['Method','Median |°|','Gate °','False alarm','Hit at '+data.mm[step]+' mm','≥90% from'],rows.map((r,i)=>[
   (i===mode?'▸ ':'')+data.modes[i],r.median_deg.toFixed(2),r.gate_deg.toFixed(2),r.hit_pct[0]+'%',r.hit_pct[step]+'%',r.mm90==null?'Not reached':r.mm90+' mm'
  ]))
  const {w,h,path,dot,text}=frame($('hitPlot')),X=x=>42+(w-64)*x/10,Y=y=>h-32-(h-50)*y/100
  for(const y of [0,25,50,75,90,100]){
   path([[X(0),Y(y)],[X(10),Y(y)]],y===90?gray:grid)
   text(y+'%',34,Y(y),gray,'right',10)
  }
  for(const x of [0,2,4,6,8,10])text(x,X(x),h-14)
  const pts=data.mm.map((mm,i)=>[X(mm),Y(chosen.hit_pct[i])])
  path(pts,red,2)
  pts.forEach(([x,y],i)=>dot(x,y,i===step?5:2,i===step?white:red))
  lines(frame($('rampPlot')),[Lab.motionFrequency(mode)],-5,5,0,80)
  $('motionDetail').textContent=data.modes[mode]+' · '+chosen.hit_pct[step]+'% flagged at '+data.mm[step]+' mm · '+chosen.hit_pct[0]+'% stationary false alarms · '+chosen.rms_deg.toFixed(2)+'° stationary RMS. '+['One up and one down ramp.','Four alternating sweeps with signs + + + −.','Two 20 µs reference tones surround a 40 µs up/down probe.','Four contiguous up/down pairs.','Same waveform as the independent bracket, with a moving reference path.'][mode]
 }
 panel.onchange=draw
 $('downloadStudy').onclick=()=>json('chimera-motion',data)
 draw()
}
