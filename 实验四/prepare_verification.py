from pathlib import Path
import json, shutil
root=Path(__file__).resolve().parent
p=root/'analyze/ESBMC/run_verification.py';s=p.read_text(encoding='utf8').replace("out.mkdir(parents=True,exist_ok=True)","out.mkdir(parents=True,exist_ok=False)")
p.write_text(s,encoding='utf8')
p=root/'analyze/ESBMC/replay_counterexamples.py';s=p.read_text(encoding='utf8')
s=s.replace('    mapping = json.loads','    for record in tp.values():\n        for key in ["solver","replay"]:\n            record[key] = record[key].replace("runs/revision_20261207", args.results.parent.relative_to(HERE).as_posix())\n    mapping = json.loads')
p.write_text(s,encoding='utf8')
p=root/'test/regenerate_summary.py';s=p.read_text(encoding='utf8').replace('ESBMC/runs/revision_20261207/results.json','ESBMC/runs/revision_20261208/results.json').replace('ESBMC/runs/revision_20261207/results.json','ESBMC/runs/revision_20261208/results.json')
p.write_text(s,encoding='utf8')
p=root/'.github/workflows/ci.yml';s=p.read_text(encoding='utf8').replace('codex/lab4-formal-revision-20261207','codex/lab4-review-20261208').replace('--output-label revision_20261207','--output-label revision_20261208')
s=s.replace('python analyze/ESBMC/run_verification.py --esbmc $esbmc','python analyze/ESBMC/run_verification.py --esbmc $esbmc --output analyze/ESBMC/runs/revision_20261208\n          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }').replace('python analyze/ESBMC/replay_counterexamples.py','python analyze/ESBMC/replay_counterexamples.py --results analyze/ESBMC/runs/revision_20261208/results.json')
s=s.replace('          python analyze/ESBMC/generate_models.py','          python analyze/ESBMC/generate_models.py\n          if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }')
# Local summaries are provenance-specific, not an aggregation of parallel CI jobs.
s=s.replace('      - name: Verify snapshots, coverage and each repair','      - name: Verify snapshots, coverage and each repair')
for rel in ['.github/workflows/ci.yml','test/ci/ci.yml']:(root/rel).write_text(s,encoding='utf8',newline='\n')
out=root/'analyze/ESBMC/runs/revision_20261208'
assert not out.exists()
# Hash all current source modules, retaining old identity list in history.
p=root/'analyze/fixtures/fixed_source_hashes.json'
shutil.copy2(p,root/'test/history/pre_revision_20261208/fixed_source_hashes.json')
import hashlib
p.write_text(json.dumps({x.relative_to(root/'project').as_posix():hashlib.sha256(x.read_bytes()).hexdigest()
 for x in (root/'project/src/marketplace').glob('*.py')},indent=2),encoding='utf8')
print('Prepared new formal output and workflow')
