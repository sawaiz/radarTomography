"""Check duration sensitivity and measure the change relative to the scatter field."""
import json
import numpy as np
from change_night import migrate,scores,attenuation,root,out
from density import pos
src='build/night_final/'
m,sub,matched=[dict(np.load(src+name+'.npz')) for name in ['matrix_H','rust915','matched']]
for a in [sub,matched]:
    np.testing.assert_array_equal(a['tx'],m['tx'])
    assert a['data'].shape==m['data'].shape
    assert np.isfinite(a['data']).all()
for key in ['nodes','freq']:
    np.testing.assert_array_equal(sub[key],matched[key])
np.testing.assert_array_equal(sub['time_s'][:len(matched['time_s'])],matched['time_s'])
assert abs(matched['time_s'][-1]-m['time_s'][-1])<1e-10
def metrics(d):
    e,s,i=d['data']
    level=lambda a:np.linalg.norm(a.ravel())
    return dict(samples=len(d['time_s']),duration_ns=d['time_s'][-1]*1e9,
                relative_change_db=20*np.log10(level(i)/level(s)),
                scatter_to_empty_db=20*np.log10(level(s)/level(e)))
summary={k:metrics(d) for k,d in zip(['openEMS','rust','truncated'],[m,sub,matched])}
x=attenuation(matched)
maps=dict(zip(['HH','both','weighted'],migrate(matched,x)))
summary['truncated']['images']=scores(maps)
np.savez_compressed(out/'matched.npz',**maps,loss=x,pos_mm=pos,grid=np.arange(-200,201,10))
corr=lambda a,b:np.corrcoef(a.ravel(),b.ravel())[0,1]
summary['truncated']['change_correlation']=corr(maps['both'],np.load(out/'rust32.npz')['subboth'])
summary['truncated']['loss_correlation']=corr(x,np.load(out/'rust32_loss.npz')['sub'])
(out/'duration.json').write_text(json.dumps(summary,indent=2)+'\n')
print(summary)
