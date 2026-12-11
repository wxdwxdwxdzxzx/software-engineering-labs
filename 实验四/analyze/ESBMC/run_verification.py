"""Run ESBMC itself; keep verification, reachability, unsupported and error states distinct."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import subprocess
import sys
import tempfile

HERE=Path(__file__).resolve().parent


def parse_assignments(text):
    values={}
    for match in re.finditer(r'^\s*([A-Za-z_]\w*)\s*=\s*(-?\d+|true|false)\b',text,re.M|re.I):
        value=match.group(2)
        values[match.group(1)]=int(value) if value.lower() not in ('true','false') else value.lower()=='true'
    return values


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--esbmc',required=True,type=Path)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--release-archive',type=Path,required=True,
                        help='Official downloaded archive, checked against tool_download.json')
    args=parser.parse_args()
    esbmc=args.esbmc.resolve()
    out=args.output.resolve()
    out.mkdir(parents=True,exist_ok=False)
    mapping=json.loads((HERE/'source_mapping.json').read_text(encoding='utf8'))
    records=[]
    # ESBMC's Windows path conversion follows the active ANSI codepage.
    # Copy byte-identical ASCII harnesses to a temporary ASCII path on all hosts.
    temp=tempfile.TemporaryDirectory(prefix='lab4-esbmc-')
    execution_dir=Path(temp.name)
    download=json.loads((HERE/'tool_download.json').read_text(encoding='utf8'))
    archive_hash=hashlib.sha256(args.release_archive.read_bytes()).hexdigest()
    if archive_hash!=download['sha256']:
        temp.cleanup()
        raise RuntimeError('ESBMC release archive SHA256 mismatch')
    version=subprocess.run([str(esbmc),'--version'],cwd=execution_dir,
        capture_output=True,text=True,encoding='utf8',errors='replace',check=False,timeout=20,
        env={**os.environ,'PYTHONUTF8':'1'})
    version_text=(version.stdout+version.stderr).strip()
    (out/'version.txt').write_text(version_text+'\n',encoding='utf8')
    if version.returncode!=0 or not re.search(r'\bESBMC\s+version\s+8\.8\b',version_text,re.I) or re.search(r'\b(error|fatal)\b',version_text,re.I):
        temp.cleanup()
        raise RuntimeError(f'ESBMC version collection failed (exit {version.returncode}): {version_text}')
    for source in (HERE/'models').glob('*.py'):
        shutil.copyfile(source,execution_dir/source.name)
    def invoke(name,model,kind):
        rel=model['path']
        source=HERE/rel
        command=[str(esbmc),source.name,'--z3','--unwind','1','--multi-property','--python',sys.executable]
        try:
            result=subprocess.run(command,cwd=execution_dir,capture_output=True,text=True,
                encoding='utf8',errors='replace',timeout=70,check=False,
                env={**os.environ,'PYTHONUTF8':'1'})
            stdout,stderr,code=result.stdout,result.stderr,result.returncode
        except subprocess.TimeoutExpired as exc:
            stdout=exc.stdout.decode('utf8',errors='replace') if isinstance(exc.stdout,bytes) else (exc.stdout or '')
            stderr=exc.stderr.decode('utf8',errors='replace') if isinstance(exc.stderr,bytes) else (exc.stderr or '')
            code=None
        (out/(name+'.stdout.txt')).write_text(stdout,encoding='utf8')
        (out/(name+'.stderr.txt')).write_text(stderr,encoding='utf8')
        combined=stdout+stderr
        if code is None:
            status='timeout'
        elif kind=='reachability' and 'VERIFICATION FAILED' in combined and '[Counterexample]' in combined and 'assertion !1' in combined:
            status='reachable'
        elif kind=='property' and code==0 and 'VERIFICATION SUCCESSFUL' in combined:
            status='verified'
        elif kind=='property' and 'VERIFICATION FAILED' in combined and '[Counterexample]' in combined:
            status='counterexample'
        elif 'unsupported' in combined.lower() or 'not supported' in combined.lower():
            status='unsupported'
        else:
            status='error'
        counterexamples=[dict(assignments=parse_assignments(block),raw=block.strip())
                         for block in combined.split('[Counterexample]')[1:]]
        record=dict(name=name,kind=kind,model=rel,model_sha256=model['sha256'],command=command,
            cwd=str(execution_dir),source_cwd=str(source.parent),exit_code=code,status=status,counterexamples=counterexamples,
            stdout=name+'.stdout.txt',stderr=name+'.stderr.txt')
        records.append(record)
        print(name,status,'exit',code,flush=True)
        if status in ['error','unsupported','timeout']:
            print(combined[-1800:],flush=True)
        return record
    for name,goal in mapping['reachability'].items():
        invoke('reach_'+name,goal['model'],'reachability')
    for snapshot,targets in mapping['versions'].items():
        for target,description in targets.items():
            invoke(snapshot+'_'+target,description['model'],'property')
    data=dict(tool='ESBMC',version=version_text,version_exit_code=version.returncode,
        executable_sha256=hashlib.sha256(esbmc.read_bytes()).hexdigest(),
        release_archive_sha256=archive_hash,release_url=download['url'],
        version_cwd=str(execution_dir),python=sys.version,
        platform=platform.platform(),solver='Z3',integer_encoding='64-bit bit-vector, bounded nonnegative input ranges',
        loop_bound=1,contains_loops=False,records=records,
        reachability_note='__ESBMC_cover(True) becomes a false assertion in this build; SAT counterexamples mean the specified branch is reachable, not a project defect.')
    (out/'results.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    assert all(r['status']=='reachable' for r in records if r['kind']=='reachability')
    expected={'baseline':'verified','fixed':'verified','injected':'counterexample'}
    assert all(r['status']==expected[r['name'].split('_')[0]] for r in records if r['kind']=='property')
    temp.cleanup()


if __name__=='__main__':
    main()
