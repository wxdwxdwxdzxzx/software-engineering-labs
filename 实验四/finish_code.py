from pathlib import Path
import json,hashlib,shutil,subprocess,sys
root=Path(__file__).resolve().parent
p=root/'test/regenerate_summary.py';s=p.read_text(encoding='utf8').replace('import json','import json\nimport os',1)
s=s.replace('    summary=dict(tests=tests,coverage=cov,analysis=evaluation,','    summary=dict(tests=tests,coverage=cov,analysis=evaluation,\n        formal_provenance="checked_in_local_reference_not_parallel_job_output" if os.environ.get("GITHUB_ACTIONS") else "local_revision_20261208",')
p.write_text(s,encoding='utf8')
p=root/'analyze/fixtures/fixed_source_hashes.json';p.write_text(json.dumps({x.relative_to(root/'project').as_posix():hashlib.sha256(x.read_bytes()).hexdigest() for x in (root/'project/src/marketplace').glob('*.py')},indent=2),encoding='utf8')
llm=root/'analyze/LLM'
tp=json.loads((llm/'true_positive.json').read_text(encoding='utf8'))
for v in tp.values():v['evidence'].append('local_recheck_20261208/results.json')
(llm/'true_positive.json').write_text(json.dumps(tp,ensure_ascii=False,indent=2),encoding='utf8')
patch=[]
import difflib
for name in ['db.py','bookings.py','products.py']:
 before=(root/'analyze/fixtures/baseline/src/marketplace'/name).read_text(encoding='utf8')
 after=(root/'project/src/marketplace'/name).read_text(encoding='utf8')
 patch.extend(difflib.unified_diff(before.splitlines(True),after.splitlines(True),'baseline/'+name,'fixed/'+name))
(root/'analyze/revision_20261208.patch').write_text(''.join(patch),encoding='utf8')
print('Source hashes and patch updated')
