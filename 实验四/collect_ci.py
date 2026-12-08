import github_ci as c
import json,subprocess,sys,shutil
from pathlib import Path
root=Path(__file__).resolve().parent
head=subprocess.check_output(['git','-C',str(c.WORKTREE),'rev-parse','HEAD'],text=True).strip()
runs=c.get('/actions/runs?branch=codex%2Flab4-review-20261208&per_page=5').json()['workflow_runs']
run=next((r for r in runs if r['head_sha']==head),None)
if run is None:print('Awaiting run registration');sys.exit(0)
jobs=c.get('/actions/runs/'+str(run['id'])+'/jobs').json()['jobs']
brief={k:run[k] for k in ['id','name','event','head_sha','status','conclusion','html_url']}
brief['jobs']=[{k:j[k] for k in ['id','name','status','conclusion','html_url','steps']} for j in jobs]
(root/'current_ci_status.json').write_text(json.dumps(brief,indent=2),encoding='utf8')
print(json.dumps({**brief,'jobs':[{k:j[k] for k in ['id','name','status','conclusion']} for j in jobs]}))
if '--download' not in sys.argv or run['status']!='completed':sys.exit(0)
assert run['conclusion']=='success'
c.authenticate()
import io,zipfile
out=root/'test/ci/revision_20261208'/str(run['id']);out.mkdir(parents=True,exist_ok=True)
for a in c.get('/actions/runs/'+str(run['id'])+'/artifacts').json()['artifacts']:
 b=c.get('/actions/artifacts/'+str(a['id'])+'/zip').content
 with zipfile.ZipFile(io.BytesIO(b)) as z:
  target=out/a['name'];target.mkdir(exist_ok=True)
  for n in z.namelist():assert (target/n).resolve().is_relative_to(target.resolve())
  z.extractall(target)
(root/'test/ci/current_run.json').write_text(json.dumps(brief,indent=2),encoding='utf8')
print('Downloaded all artifacts from this run')
