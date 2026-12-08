"""Derive defect detection from explicit review metadata, not round completion."""
def derive_detection(data):
    result={}
    for defect,entry in data['defects'].items():
        round_info=data['rounds'][entry['round']]
        report_id=entry.get('report_id')
        reports={r['id']:r for r in round_info.get('reports',[])}
        report=reports.get(report_id,{})
        state='unknown'
        reporting=entry.get('reporting_status','unknown')
        evidence=entry.get('review_evidence',[])
        selected=report.get('selected_for_review')
        classification=report.get('classification')
        raw=report.get('raw_report')
        if round_info['analysis_status']=='not_evaluated':
            assert reporting=='unknown' and not report_id, 'unanalysed round cannot claim a report'
            state='not_evaluated'
        elif reporting=='not_reported':
            if round_info['analysis_status']=='completed' and round_info.get('raw_answer') and evidence:
                state='missed'
        elif reporting=='reported' and raw:
            if selected is False: state='reported_not_selected'
            elif selected is True and classification=='TP' and evidence: state='detected'
            elif selected is True and classification=='FP' and evidence: state='false_report'
            else: state='unconfirmed'
        result[defect]=dict(status=state,round=entry['round'],analysis_status=round_info['analysis_status'],
            source=round_info.get('source'),input_conditions=round_info.get('input_conditions'),
            reporting_status=reporting,report_id=report_id,selected_for_review=selected,
            classification=classification,raw_report=raw,review_evidence=evidence)
    return result
