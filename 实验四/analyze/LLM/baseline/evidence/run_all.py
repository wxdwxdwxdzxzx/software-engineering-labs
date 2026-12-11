import json,sys,subprocess,platform,sqlite3
from pathlib import Path
import PIL
folder=Path(__file__).resolve().parent
project=Path(sys.argv[1]).resolve()
scripts=['probe.py','probe_legacy.py','probe_startup_state.py','verify_guards.py']
runs=[]
for script in scripts:
 command=[sys.executable,str(folder/script),str(project)]
 result=subprocess.run(command,text=True,capture_output=True)
 runs.append({'command':command,'exit_status':result.returncode,'stdout':result.stdout,'stderr':result.stderr})
report={'environment':{'python':sys.version,'platform':platform.platform(),'sqlite':sqlite3.sqlite_version,'pillow':PIL.__version__},'note':'Probe scripts catch the reported candidate exceptions; exit_status=0 alone is not a correctness pass. Each run creates temporary databases and removes them on exit. Legacy v4 data is a synthetic schema fixture. Concurrent startup outcomes vary with scheduling.','runs':runs}
(folder/'run_log.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
print(json.dumps(report,ensure_ascii=False,indent=2))
