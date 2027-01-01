const assert=require('node:assert/strict')
const L=require('./chirp')
for(const fs of [16,40,80])for(let m=0;m<5;m++){
 const w=L.make(m,fs),opt={delay:2.011,cfo:35000,phase:.5}
 const capture=L.simulate(w,opt,()=>0)
 const r=L.analyze(w,capture,true)
 assert(r.score>.94)
 if(m===1)assert.equal(r.delay,null)
 if([0,3,4].includes(m)){
  assert(Math.abs(r.delay-opt.delay)<.002)
  assert(Math.abs(r.phase-opt.phase)<.025)
  assert(Math.abs(r.cfo-opt.cfo)<300)
 }
 if(fs===16)assert.throws(()=>L.packC5(w))
 else assert.equal(L.packC5(w).byteLength,w.n*4)
}
const ref=L.make(3,40)
assert.equal(ref.n,2048)
assert.equal(ref.freq[1]-ref.freq[0],10/1024)
const words=new DataView(L.packC5({fs:40,n:2,ref:new Float64Array([1,-1,-1,1])}))
assert.equal(words.getUint32(0,true),511+(513<<10))
assert.equal(words.getUint32(4,true),513+(511<<10))
console.log('Waveform, capture and ZSDR packing checks passed')

for(const m of [3,4]){
 const w=L.make(m,80,40)
 assert.equal(w.n,4096)
 const r=L.analyze(w,L.simulate(w,{delay:2.011,cfo:-35000,phase:.5},()=>0))
 assert(Math.abs(r.delay-2.011)<.001 && Math.abs(r.phase-.5)<.02)
}

const study=JSON.parse(require('node:fs').readFileSync(__dirname+'/../../docs/console/chirp-motion.json'))
assert.equal(study.rows.length,18)
for(const row of study.rows){
 for(const result of [row,row.strict,row.unstressed,row.unstressed?.strict].filter(Boolean)){
  assert.equal(result.hit_pct.length,study.mm.length)
  assert(result.hit_pct.every(n=>n>=0&&n<=100))
 }
}
for(let mode=0;mode<5;mode++){
 const freq=L.motionFrequency(mode)
 assert.equal(freq.length,1280)
 assert(freq.every(f=>Math.abs(f)<=5))
}
assert.deepEqual(L.motionFrequency(2),L.motionFrequency(4))
assert.equal(L.motionFrequency(2)[0],1.25)
