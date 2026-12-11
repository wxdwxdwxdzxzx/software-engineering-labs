"""Supplementary region lifecycle audit, separate from the 61-case suite."""
from pathlib import Path
import argparse,json,os,subprocess,sys,tempfile
ROOT=Path(__file__).resolve().parents[1]

def child(target):
    sys.path.insert(0,str(Path(target).resolve()/'src'))
    from marketplace.app import Market
    from marketplace.domain import ManualClock,BusinessError
    records=[]
    with tempfile.TemporaryDirectory() as tmp:
        for size in [45,81,85,86]:
            m=Market(Path(tmp)/f'region-{size}.sqlite',ManualClock())
            m.auth.register('13800000021','region-audit','AuditSafe123!','seller')
            token=m.auth.login('13800000021','AuditSafe123!')
            region='甲'*size
            item=dict(region_length=size)
            try:place=m.places.save(token,region,'public meeting point',city='',district='')
            except BusinessError as error:
                item.update(place_saved=False,rejected_at='Places.save',exception=type(error).__name__,message=str(error))
            else:
                item['place_saved']=True
                draft=m.products.create_draft(token,meeting_place_id=place,handoff_method='仅面交')
                item.update(product_created=True,stored_region_length=len(draft['meeting_region']))
                try:
                    edited=m.products.edit_product(token,draft['id'],draft['version'],title='changed title')
                    item.update(title_edit='passed',edited_region_length=len(edited['meeting_region']))
                except BusinessError as error:
                    item.update(title_edit='rejected',exception=type(error).__name__,message=str(error))
            records.append(item)
    print(json.dumps(records,ensure_ascii=False))

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--child');args=parser.parse_args()
    if args.child:child(args.child);return
    out=ROOT/'analyze/region_review_20261209';out.mkdir(exist_ok=False)
    records={}
    for label,part in [('baseline','analyze/fixtures/baseline'),('injected','analyze/fixtures/injected'),('fixed','project')]:
        command=[sys.executable,str(Path(__file__).resolve()),'--child',str(ROOT/part)]
        r=subprocess.run(command,capture_output=True,text=True,encoding='utf8',env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'})
        (out/(label+'.stdout.txt')).write_text(r.stdout,encoding='utf8')
        (out/(label+'.stderr.txt')).write_text(r.stderr,encoding='utf8')
        assert r.returncode==0,(label,r.stdout,r.stderr)
        cases=json.loads(r.stdout);assert len(cases)==4
        for case in cases:
            if case['region_length']==86:assert case['place_saved'] is False and case['rejected_at']=='Places.save'
            else:
                assert case['place_saved'] and case['product_created'] and case['stored_region_length']==case['region_length']
                assert case['title_edit']==('passed' if label=='fixed' else 'rejected')
        records[label]=dict(command=command,exit_code=r.returncode,cases=cases)
    (out/'results.json').write_text(json.dumps(dict(status='passed',scope='additional_audit_not_in_61_cases',date='2026-12-09',records=records),ensure_ascii=False,indent=2),encoding='utf8')
    print('Supplementary 45/81/85/86 character region checks matched all three snapshots.')
if __name__=='__main__':main()
