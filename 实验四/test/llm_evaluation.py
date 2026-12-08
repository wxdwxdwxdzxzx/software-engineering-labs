"""Summarize selected reports without conflating distinct models/input rounds."""
import json

def evaluate_rounds(root,status,active_tp,active_fp):
    def read(path):return json.loads((root/path).read_text(encoding='utf8'))
    assert status['schema_version']==2
    result={}
    selected_ids=set()
    for rid,info in status['rounds'].items():
        tp=read(info['true_positive']);fp=read(info['false_positive'])
        all_reports={**tp,**fp}
        assert not (set(tp)&set(fp)),rid
        selected=info['selected_reports']
        assert len(set(selected))==len(selected) and set(selected)<=set(all_reports),rid
        t=sum(k in tp for k in selected);f=sum(k in fp for k in selected)
        ids={rid+':'+k for k in selected}
        assert not (ids&selected_ids)
        selected_ids|=ids
        result[rid]=dict(source=info['source'],snapshot=info['snapshot'],input_conditions=info['input_conditions'],
            analysis_status=info['analysis_status'],raw_answer=info['raw_answer'],
            all_reviewed=dict(true_positive=len(tp),false_positive=len(fp),false_report_share=len(fp)/(len(tp)+len(fp)) if tp or fp else None),
            selected=dict(report_ids=selected,count=t+f,true_positive=t,false_positive=f,false_report_share=f/(t+f) if t+f else None))
    active_ids={item['round']+':'+item['report_id'] for item in [*active_tp.values(),*active_fp.values()]}
    assert len(active_tp)+len(active_fp)==len(active_ids)<=5
    assert active_ids==selected_ids,(active_ids,selected_ids)
    return dict(status=status['status'],selected=len(active_ids),true_positive=len(active_tp),false_positive=len(active_fp),
        false_report_share=None,aggregate_kind='mixed_source_report_organization_not_single_model_metric',
        scopes=status['scopes'],rounds=result,
        formula='FP/(TP+FP) only within the stated round; no pooled model performance ratio.')
