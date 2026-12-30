const red='#ff572e',blue='#97caff',white='#f3f2ec',gray='#aaa9a4',grid='#363636',palette=[red,blue,'#f5cb70','#86dbad','#c29af4','#ed9cb7','#f7f5eb','#88d6db']
const deg=v=>v==null?'—':(v>0?'+':'')+String(Math.round(v*10)/10).replace('-','−')+'°'
function frame(canvas){
 const d=Math.min(devicePixelRatio||1,2),w=canvas.clientWidth,h=canvas.clientHeight
 if(canvas.width!==Math.round(w*d)||canvas.height!==Math.round(h*d)){canvas.width=Math.round(w*d);canvas.height=Math.round(h*d)}
 const g=canvas.getContext('2d')
 g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,w,h)
 function path(pts,col,width=1,fill=null){
  g.beginPath();for(let i=0;i<pts.length;i++){if(!i)g.moveTo(...pts[i]);else g.lineTo(...pts[i])}
  if(fill){g.fillStyle=fill;g.fill()}if(col){g.strokeStyle=col;g.lineWidth=width;g.stroke()}
 }
 function text(s,x,y,col=gray,align='center',size=11,font='Menlo,monospace'){
  g.font=size+'px '+font;g.textAlign=align;g.textBaseline='middle';g.fillStyle=col;g.fillText(s,x,y)
 }
 function dot(x,y,r,col){g.beginPath();g.arc(x,y,r,0,pi*2);g.fillStyle=col;g.fill()}
 return {w,h,g,path,text,dot}
}
function polar(F,curves,peaks,floor,history,envelope=null,n=8){
 const {w,h,g,path,text,dot}=F
 const x=w/2,y=h-27,R=Math.min(w*.5-34,h-68),sm=w<500
 const at=(a,r)=>[x+r*sin(a*rad),y-r*cos(a*rad)]
 const pos=(i,v)=>at(i*.5-90,R*(.085+.915*clamp(1+v/floor)))
 const arc=r=>{g.beginPath();g.arc(x,y,r,pi,2*pi);g.stroke()}
 const bg=g.createRadialGradient(x,y,0,x,y,R);bg.addColorStop(0,'#2c201a');bg.addColorStop(1,'#141414')
 g.fillStyle=bg;g.beginPath();g.arc(x,y,R,pi,2*pi);g.fill()
 for(let j=1;j<=10;j++){g.strokeStyle=j%2?'#292929':'#414141';g.lineWidth=.85;arc(R*(.085+.0915*j))}
 for(let a=-90;a<=90;a++){
  if(a%15===0){
   path([[x,y],at(a,R)],a===0?'#666':'#3b3b3b')
   if(!sm||a%30===0)text(deg(a),...at(a,R+23),a===0?white:gray,'center',sm?9:11)
  }
  path([at(a,R+2),at(a,R+(a%5?5:10))],a%5?'#484848':'#aaa')
 }
 g.strokeStyle='#888';arc(R)
 for(let j=1;j<=4;j++)text('−'+Math.round(floor*j/5),x+6,y-R*(1-.183*j),'#898989','left',sm?8:10)
 if(envelope){
  const edge=envelope.map((v,i)=>at(i/2-90,R*(.085+.86*clamp(1+v/15))))
  const wash=g.createLinearGradient(x,y,x,y-R)
  wash.addColorStop(0,'#ff401006');wash.addColorStop(.65,'#ef4e1744');wash.addColorStop(1,'#ff732692')
  path([...edge,[x,y]],null,1,wash)
  for(let j=1;j<=32;j++){
   const scale=j/32
   path(edge.map(([X,Y])=>[x+(X-x)*scale,y+(Y-y)*scale]),j===32?'#e78253':'rgba(255,97,37,'+(.065+scale*.46)+')',j===32?1.2:.88)
  }
 }
 for(let k=0;k<curves.length;k++){
  const color=k?blue:red,s=curves[k],pts=s.map((v,i)=>pos(i,v))
  const fade=g.createLinearGradient(x,y,x,y-R)
  fade.addColorStop(0,color+'0b');fade.addColorStop(.55,color+'55');fade.addColorStop(1,color+'ec')
  path([...pts,[x,y]],null,1,fade)
  g.save();g.clip()
  for(let a=-90;a<90;a+=.75)path([[x,y],at(a,R)],color+'60',.65)
  for(let j=1;j<=64;j++){g.strokeStyle=color+'44';g.lineWidth=.7;arc(j*R/64)}
  g.restore()
  if(history)history.forEach((prev,j)=>path(prev.map((v,i)=>pos(i,v)),color+Math.round(16+76*j/history.length).toString(16),.75))
  g.shadowColor=color;g.shadowBlur=8;path(pts,color,2);g.shadowBlur=0
 }
 const placed=[]
 peaks.forEach((a,i)=>{
  const v=curves[Math.min(i,curves.length-1)][Math.round((a+90)*2)]
  const pt=pos(Math.round((a+90)*2),v),end=at(a,R+9)
  g.setLineDash([3,5]);path([[x,y],end],'#f4e3d59c');g.setLineDash([])
  dot(...pt,5,'#111');dot(...pt,3.2,white)
  let X=clamp(pt[0]+(a<0?-42:42),31,w-31),Y=clamp(pt[1]-19,14,y-20)
  if(placed.some(([u,v])=>Math.abs(X-u)<64&&Math.abs(Y-v)<28))Y+=31
  placed.push([X,Y]);path([pt,[X,Y]],white)
  g.fillStyle=white;g.fillRect(X-29,Y-11,58,22);text(deg(a),X,Y+1,'#111','center',12)
 })
 g.fillStyle='#111';g.fillRect(x-48,y-5,96,12)
 for(let j=0;j<n;j++){g.fillStyle=red;g.fillRect(x-40+80*j/n,y-2,52/n,6)}
 return (u,v)=>{const a=clamp(Math.round(Math.atan2(u-x,y-v)/rad*2)/2,-90,90);return deg(a)+'   '+curves.map(s=>s[Math.round((a+90)*2)].toFixed(1)+' dB').join(' / ')}
}
function lines(F,series,lo,hi,x0,x1,unit='',fill=false){
 const {w,h,g,path,text}=F,L=49,T=14,W=w-76,H=h-50
 for(let j=0;j<=4;j++){
  const y=T+H*j/4;path([[L,y],[L+W,y]],grid)
  text(+(hi-(hi-lo)*j/4).toFixed(2)+unit,L-8,y,gray,'right',10)
 }
 const ticks=w<450?4:8
 for(let j=0;j<=ticks;j++){
  const x=L+W*j/ticks;path([[x,T],[x,T+H]],'#2a2a2a')
  text(+(x0+(x1-x0)*j/ticks).toFixed(2),x,h-17,gray,'center',10)
 }
 series.forEach((s,j)=>{
  const pts=s.map((v,i)=>[L+W*i/Math.max(1,s.length-1),T+H*clamp((hi-v)/(hi-lo))])
  if(fill&&j===0){const bg=g.createLinearGradient(0,T,0,T+H);bg.addColorStop(0,red+'85');bg.addColorStop(1,red+'05');path([[L,T+H],...pts,[L+W,T+H]],null,1,bg)}
  path(pts,palette[j%8],1.6);if(pts.length===1)F.dot(...pts[0],3,palette[j%8])
 })
 return (x,y)=>{const r=clamp((x-L)/W);return (x0+r*(x1-x0)).toFixed(2)+'  /  '+series.slice(0,4).map(s=>s[Math.round(r*(s.length-1))]?.toFixed(2)+unit).join(' · ')}
}
const colors=seq(256,i=>{
 const ramp=[[14,14,15],[38,28,44],[105,32,50],[202,51,32],[255,95,34],[255,191,93],[255,252,205]]
 const t=i/255*5.999,n=Math.floor(t);return ramp[n].map((v,j)=>Math.round(v+(ramp[n+1][j]-v)*(t-n)))
})
function heat(F,data,x0,x1,y0,y1,span,video=null){
 const {w,h,g,path,text}=F,n=data.length,m=data[0].length
 const L=44,T=12,W=w-71,H=h-48
 const temp=document.createElement('canvas');temp.width=n;temp.height=m
 const c=temp.getContext('2d'),im=c.createImageData(n,m)
 let mx=1e-12
 data.forEach(s=>mx=Math.max(mx,...s))
 for(let i=0;i<n;i++)for(let j=0;j<m;j++){
  const v=clamp(1+db(data[i][j]/mx)/span)
  im.data.set([...colors[Math.round(v*255)],video?Math.round(v*v*245):255],4*((m-1-j)*n+i))
 }
 c.putImageData(im,0,0)
 if(video&&video.readyState>1)g.drawImage(video,L,T,W,H)
 g.drawImage(temp,L,T,W,H)
 for(let i=0;i<=4;i++){
  const x=L+i*W/4,y=T+H-i*H/4
  path([[x,T],[x,T+H]],'#eeeeee26');path([[L,y],[L+W,y]],'#eeeeee26')
  text(+(x0+i*(x1-x0)/4).toFixed(2),x,h-16);text(+(y0+i*(y1-y0)/4).toFixed(2),L-6,y,gray,'right',10)
 }
 return (x,y)=>{
  const u=clamp((x-L)/W),v=clamp(1-(y-T)/H)
  return [x0+u*(x1-x0),y0+v*(y1-y0),db(data[Math.round(u*(n-1))][Math.round(v*(m-1))]/mx)].map(x=>x.toFixed(1)).join(' / ')+' dB'
 }
}
function phases(F,H,k){
 const {w,h,g,path,dot,text}=F,cols=Math.min(w<470?3:4,H.length),rows=Math.ceil(H.length/cols)
 H.forEach((s,i)=>{
  const x=(i%cols+.5)*w/cols,y=(Math.floor(i/cols)+.44)*h/rows,r=Math.min(w/cols,h/rows)*.31
  const p=arg(s[k]),pt=[x+r*.88*cos(p*rad),y-r*.88*sin(p*rad)]
  for(let j=0;j<60;j++){const a=j*pi/30;path([[x+cos(a)*r,y+sin(a)*r],[x+cos(a)*r*(j%5?.96:.88),y+sin(a)*r*(j%5?.96:.88)]],j%5?'#555':'#ddd')}
  path([[x,y],pt],red,2);dot(x,y,3,red);dot(...pt,4,white)
  text('RX '+(i+1)+'   '+deg(Math.round(p)),x,y+r+16,white,'center',r<38?9:11)
 })
}
