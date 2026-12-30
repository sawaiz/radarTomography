// Run with node apps/rf/test_array.cjs. No browser or radio required.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const vm = require('node:vm')
const dsp = vm.runInNewContext(fs.readFileSync(__dirname + '/array.js','utf8') +
  '\n;({model, spectrum, maxima, simulateCube, radar})')
const c = {layout:'4x2',mhz:2412,bw:20,a:-26,b:38,el:0,snr:24,sources:2,
  spacing:.5,da:45,db:148,range:22,r2:54,speed:1.75,v2:-2,filter:0,look:0}
const peaks = dsp.maxima(dsp.spectrum(dsp.model(c,0),c),2)
assert.deepEqual([...peaks],[-26,38])
for (const bw of [10,20,40,80]) {
  const settings = {...c,bw}
  const recording = JSON.parse(JSON.stringify(dsp.simulateCube(settings,0)))
  const result = dsp.radar(settings,0,recording)
  assert.deepEqual(result.targets,dsp.radar(settings,0).targets)
  result.targets.sort((a,b)=>a[0]-b[0])
  for (const [i,[range,velocity,angle]] of [[22,1.75,-26],[54,-2,38]].entries()) {
    const [r,v,a] = result.targets[i]
    assert.ok(Math.abs(range-r) <= result.dr/2, 'range at '+bw+' MHz')
    assert.ok(Math.abs(velocity-v) <= result.dv/2, 'velocity at '+bw+' MHz')
    assert.ok(Math.abs(angle-a) <= 1, 'angle at '+bw+' MHz')
  }
}
console.log('MUSIC and radar replay checks passed')
