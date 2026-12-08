"""Local fault-injection check of N02 process cleanup; not a business test count."""
from pathlib import Path
import sys,runpy,tempfile,subprocess,json
from unittest.mock import patch
root=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(root/'test/integration'),str(root/'project/src')]
test=runpy.run_path(str(root/'test/integration/test_revision.py'))['test_N02_independent_processes']
real_popen=subprocess.Popen
records=[]
for mode in ['second_creation_failure','communicate_timeout','child_import_failure']:
    children=[]
    def create(*args,**kwargs):
        if mode=='second_creation_failure' and len(children)==1:raise OSError('controlled Popen failure')
        if mode=='child_import_failure' and not children:
            args=([sys.executable,'-c',"raise RuntimeError('controlled import failure')"],)
        p=real_popen(*args,**kwargs);children.append(p)
        if mode=='communicate_timeout' and len(children)==1:
            def timeout(*args,**kwargs):raise subprocess.TimeoutExpired('controlled communicate timeout',.01)
            p.communicate=timeout
        return p
    with tempfile.TemporaryDirectory() as tmp:
        try:
            with patch('subprocess.Popen',create):test(Path(tmp))
        except (OSError,subprocess.TimeoutExpired,AssertionError) as error:
            assert children
            assert all(p.poll() is not None for p in children)
            assert all(p.stdout.closed and p.stderr.closed for p in children)
            records.append(dict(scenario=mode,exception=type(error).__name__,children=len(children),all_reaped=True,pipes_closed=True))
        else:raise AssertionError('controlled failure did not occur')
out=root/'test/strict_acceptance';out.mkdir(exist_ok=True)
(out/'process_cleanup_paths.json').write_text(json.dumps(dict(kind='local_controlled_failure_validation_not_business_suite',records=records),indent=2),encoding='utf8')
print('Three controlled failure paths: every child reaped and all pipes closed.')
