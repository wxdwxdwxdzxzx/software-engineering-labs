from contextlib import closing
import sys,tempfile,threading,json,sqlite3
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from marketplace.app import Market
with tempfile.TemporaryDirectory(prefix='shiguang-startup-state-') as td:
 out=[]
 for case in range(30):
  db=Path(td)/f'case-{case}.sqlite'
  barrier=threading.Barrier(4)
  def launch(i):
   barrier.wait()
   try: Market(db);return 'ok'
   except Exception as e:return type(e).__name__+': '+str(e)
  with ThreadPoolExecutor(max_workers=4) as pool: result=list(pool.map(launch,range(4)))
  with closing(sqlite3.connect(db)) as conn: version=conn.execute('PRAGMA user_version').fetchone()[0]
  try: Market(db); restart='ok'
  except Exception as e:restart=type(e).__name__+': '+str(e)
  if any(x!='ok' for x in result):out.append({'round':case,'results':result,'version_after':version,'restart':restart})
 print(json.dumps({'rounds':30,'failed_rounds':len(out),'restart_failure_count':sum(x['restart']!='ok' for x in out),'examples':out[:3]},ensure_ascii=False))
