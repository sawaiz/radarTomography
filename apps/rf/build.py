"""Bundle both offline viewers without changing the last exported C3 session."""
import json
from pathlib import Path
src=Path(__file__).parent
doc=(src/'shell.html').read_text()
doc=doc.replace('<link rel="stylesheet" href="../rf/console.css">','<style>\n'+(src/'console.css').read_text()+'</style>')
for name in ['array','plots','receiver','chirp','lab','console']:
    doc=doc.replace(f'<script src="../rf/{name}.js"></script>','<script>\n'+(src/(name+'.js')).read_text()+'</script>')
reports=[json.loads((src.parents[1]/'docs'/'console'/f'lab-{bw}.json').read_text()) for bw in (10,20,40)]
doc=doc.replace('<script type="application/json" id="c3-session">', '<script type="application/json" id="labResults">'+json.dumps(reports)+'</script>\n<script type="application/json" id="c3-session">')
motion=json.loads((src.parents[1]/'docs/console/chirp-motion.json').read_text())
doc=doc.replace('<script type="application/json" id="c3-session">','<script type="application/json" id="motionResults">'+json.dumps(motion)+'</script>\n<script type="application/json" id="c3-session">')
mark='<!-- C3_SESSION -->'
for name in ['c3_desktop','c3_vision']:
    target=src.parent/name/'index.html'
    payload=target.read_text().split(mark)[1]
    result=doc.replace(mark+'\n{}\n'+mark,mark+payload+mark)
    if name=='c3_vision':result=result.replace('</style>','button,.btn,select,aside button{min-height:48px} body{font-size:16px}</style>')
    target.write_text(result)
