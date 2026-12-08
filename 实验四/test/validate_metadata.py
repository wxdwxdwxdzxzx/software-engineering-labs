"""Synthetic metadata checks, distinct from actual model and business results."""
import copy,json,tempfile
from pathlib import Path
from llm_detection import derive_detection
from junit_identity import read_cases
from llm_evaluation import evaluate_rounds
ROOT=Path(__file__).resolve().parents[1]
def main():
    actual=json.loads((ROOT/'analyze/LLM/defect_reviews.json').read_text(encoding='utf8'))
    original=copy.deepcopy(actual)
    for defect,entry in actual['defects'].items():
        if actual['rounds'][entry['round']]['analysis_status']=='not_evaluated':
            assert derive_detection(actual)[defect]['status']=='not_evaluated'
    assert actual==original
    data=dict(rounds={'snapshot_B':dict(analysis_status='not_evaluated',raw_answer=None,reports=[])},
        defects={d:dict(round='snapshot_B',reporting_status='unknown',report_id=None,review_evidence=[]) for d in ['INJ-01','INJ-02','INJ-03']})
    run=data['rounds']['snapshot_B'];run.update(analysis_status='completed',raw_answer='synthetic_answer.md')
    run['reports']=[dict(id='R1',raw_report='synthetic_answer.md#R1',selected_for_review=True,classification='TP'),dict(id='R3',raw_report='synthetic_answer.md#R3',selected_for_review=False,classification=None)]
    data['defects']['INJ-01'].update(reporting_status='reported',report_id='R1',review_evidence=['synthetic_replay'])
    data['defects']['INJ-02'].update(reporting_status='not_reported',review_evidence=['synthetic_full_answer_review'])
    data['defects']['INJ-03'].update(reporting_status='reported',report_id='R3',review_evidence=[])
    result=derive_detection(data)
    assert [result[k]['status'] for k in data['defects']]==['detected','missed','reported_not_selected']
    assert result['INJ-01']['raw_report']=='synthetic_answer.md#R1'
    assert result['INJ-03']['raw_report']=='synthetic_answer.md#R3'
    run['reports'][0]['classification']=None
    assert derive_detection(data)['INJ-01']['status']=='unconfirmed'
    run['reports'][0]['classification']='FP'
    assert derive_detection(data)['INJ-01']['status']=='false_report'
    data['defects']['INJ-02']['review_evidence']=[]
    assert derive_detection(data)['INJ-02']['status']=='unknown'
    run['reports'][0]['classification']='TP';data['defects']['INJ-01']['review_evidence']=[]
    assert derive_detection(data)['INJ-01']['status']=='unconfirmed'
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'cases.xml'
        path.write_text('<testsuite><testcase classname="a" name="same"/><testcase classname="b" name="same"/></testsuite>')
        assert len(read_cases(path))==2
        path.write_text('<testsuite><testcase classname="a" name="same"/><testcase classname="a" name="same"/></testsuite>')
        try:read_cases(path)
        except AssertionError:pass
        else:raise AssertionError('duplicate identity not rejected')
        # Two genuinely different rounds must retain different denominators.
        directory=Path(tmp)
        for filename,records in [('a_tp.json',{k:{} for k in ['F01','F02','F03','F04']}),('b_tp.json',{k:{} for k in ['INJ-01','INJ-02','INJ-03']}),('empty.json',{})]:
            (directory/filename).write_text(json.dumps(records),encoding='utf8')
        rounds={
            'a':dict(source='synthetic original model',snapshot='baseline',input_conditions={'known_injections':False},analysis_status='completed',raw_answer='a.md',true_positive='a_tp.json',false_positive='empty.json',selected_reports=['F01','F03']),
            'b':dict(source='synthetic directed review',snapshot='injected',input_conditions={'known_injections':True},analysis_status='completed',raw_answer='b.md',true_positive='b_tp.json',false_positive='empty.json',selected_reports=['INJ-01','INJ-02','INJ-03'])}
        active={rid+':'+key:dict(round=rid,report_id=key) for rid,info in rounds.items() for key in info['selected_reports']}
        evaluation=evaluate_rounds(directory,dict(schema_version=2,status='completed',scopes={'baseline':'completed','injected':'completed'},rounds=rounds),active,{})
        assert evaluation['selected']==5 and evaluation['true_positive']==5
        assert evaluation['false_report_share'] is None
        assert evaluation['rounds']['a']['all_reviewed']['true_positive']==4
        assert evaluation['rounds']['a']['selected']['true_positive']==2
        assert evaluation['rounds']['b']['all_reviewed']['true_positive']==3
        assert evaluation['rounds']['b']['input_conditions']['known_injections'] is True
        assert rounds['a']['selected_reports']==['F01','F03']
    status=json.loads((ROOT/'analyze/LLM/status.json').read_text(encoding='utf8'))
    if status.get('schema_version')==2:
        load=lambda p:json.loads((ROOT/p).read_text(encoding='utf8'))
        evaluated=evaluate_rounds(ROOT,status,load('analyze/LLM/true_positive.json'),load('analyze/LLM/false_positive.json'))
        assert evaluated['selected']<=5
        for info in status['rounds'].values():
            assert (ROOT/info['raw_answer']).is_file()
        for item in derive_detection(actual).values():
            if item['status']=='detected':
                assert (ROOT/item['raw_report'].split('#',1)[0]).is_file()
                assert item['review_evidence'] and all((ROOT/e.split('#',1)[0]).is_file() for e in item['review_evidence'])
    record=dict(kind='synthetic_metadata_and_validator_checks_not_model_results',status='passed',
        checks=['not_evaluated','detected_with_evidence','missed_only_after_full_review','reported_not_selected','raw_report_preserved','unknown_not_counted','TP_FP_separate','duplicate_identity_rejected','mixed_round_five_sample_denominators','no_pooled_model_ratio','real_material_references_when_schema_v2'],real_review_input_unchanged=actual==original)
    (ROOT/'test/results/metadata_validation.json').write_text(json.dumps(record,indent=2),encoding='utf8')
    print('Synthetic metadata and JUnit identity checks passed (not actual model results).')
if __name__=='__main__':main()
