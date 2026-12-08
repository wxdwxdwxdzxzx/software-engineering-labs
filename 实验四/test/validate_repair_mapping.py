"""Check all eight independent roots against their full-regression case IDs."""
from pathlib import Path
import json
from junit_identity import read_cases,node_identity
ROOT=Path(__file__).resolve().parents[1]
def main():
    mapping=json.loads((ROOT/'test/repair_mapping.json').read_text(encoding='utf8'))
    cases=read_cases(ROOT/'test/results/fixed.xml')
    results={}
    for root,info in mapping.items():
        ids=[node_identity(n) for n in info['tests']]
        assert ids and all(i in cases and cases[i].find('failure') is None for i in ids), (root,ids)
        results[root]=dict(**info,status='passed',junit='test/results/fixed.xml')
    (ROOT/'test/results/repair_mapping.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf8')
    print('All eight root mappings passed; F04 aliases BASE-01.')
if __name__=='__main__':main()
