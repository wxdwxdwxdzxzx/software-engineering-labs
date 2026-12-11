"""Validate the retained current evidence graph and immutable source identities."""
import hashlib,json,re
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
def read(rel):return json.loads((ROOT/rel).read_text(encoding='utf8'))
def require(ref):
    path=ROOT/ref.split('#',1)[0]
    assert path.is_file(),ref
    return path
def main():
    count=0
    for path in ROOT.rglob('*.json'):
        if not any(p in path.parts for p in ['.local','__pycache__','build']):json.loads(path.read_text(encoding='utf8'));count+=1
    for label,part in [('baseline','analyze/fixtures/baseline'),('injected','analyze/fixtures/injected'),('fixed','project')]:
        for rel,digest in read(f'analyze/fixtures/{label}_source_hashes.json').items():
            assert hashlib.sha256(require(part+'/'+rel).read_bytes()).hexdigest()==digest,(label,rel)
    for path,item in read('analyze/LLM/source_map.json')['original_files'].items():
        assert hashlib.sha256(require(path).read_bytes()).hexdigest()==item['sha256'],path
    status=read('analyze/LLM/status.json')
    for info in status['rounds'].values():
        for key in ['raw_answer','original_prompt','true_positive','false_positive']:
            if info.get(key):require(info[key])
    for tool in ['Bandit','Pylint','LLM','ESBMC']:
        for category in ['true_positive','false_positive']:
            for item in read(f'analyze/{tool}/{category}.json').values():
                for evidence in item.get('evidence',[]):
                    # Original Bandit/Pylint evidence uses tool-relative paths and prose locators.
                    if tool in ['Bandit','Pylint']:
                        if not re.search(r'\.(py|json|xml|txt)(?:\b|:)',evidence):continue
                        short=evidence.split(': ',1)[0].split('#',1)[0]
                        short=short.split(':',1)[0]
                        choices=[ROOT/short,ROOT/'analyze'/short,ROOT/'analyze'/tool/short,ROOT/'analyze/fixtures'/short]
                        assert any(p.is_file() for p in choices),evidence
                    elif tool=='ESBMC' and evidence.startswith('runs/'):
                        require('analyze/ESBMC/'+evidence)
                    else:require(evidence)
    index=read('analyze/ESBMC/current.json')
    for info in index['runs'].values():
        result=read(info['results']);assert result['version_exit_code']==0
        assert result['version'].startswith('ESBMC version 8.8')
        assert result['release_archive_sha256']==read('analyze/ESBMC/tool_download.json')['sha256']
        for item in result['records']:
            base=Path(info['results']).parent
            for key in ['stdout','stderr']:require((base/item[key]).as_posix())
            model=require('analyze/ESBMC/'+item['model'])
            assert hashlib.sha256(model.read_bytes()).hexdigest()==item['model_sha256']
        replay=read((Path(info['results']).parent/'counterexample_replay.json').as_posix())
        assert len(replay['records'])==9
    # Every saved discovery/minimization input is retained and byte-identical.
    experiment=read('test/fuzz/results/experiment.json')
    for failure in experiment['failures']:
        for key,hashkey in [('original','sha256'),('minimized','minimized_sha256')]:
            assert hashlib.sha256(require('test/fuzz/'+failure[key]).read_bytes()).hexdigest()==failure[hashkey]
    record=dict(status='passed',parsed_json_files=count,source_snapshots='hash_matched',original_model_files='hash_matched',current_evidence_references='resolved')
    (ROOT/'test/results/evidence_validation.json').write_text(json.dumps(record,indent=2),encoding='utf8')
    print('Retained evidence references and source/model hashes validated.')
if __name__=='__main__':main()
