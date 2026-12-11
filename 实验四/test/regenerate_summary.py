"""Derive current summaries from JUnit, measured calls, coverage and tool records."""
import json
import argparse
import os
from pathlib import Path
import xml.etree.ElementTree as ET
from llm_detection import derive_detection
from llm_evaluation import evaluate_rounds

ROOT=Path(__file__).resolve().parents[1]
def read(path): return json.loads((ROOT/path).read_text(encoding="utf8"))
def write(path,data): (ROOT/path).write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding="utf8")
def junit(label):
    cases=list(ET.parse(ROOT/f"test/results/{label}.xml").getroot().iter("testcase"))
    records=dict(total=len(cases),passed=0,failed=0,errors=0,skipped=0)
    for case in cases:
        outcome="errors" if case.find("error") is not None else "failed" if case.find("failure") is not None else "skipped" if case.find("skipped") is not None else "passed"
        records[outcome]+=1
    records["unit"]=sum("unit" in c.attrib.get("classname","") for c in cases)
    records["integration"]=sum("integration" in c.attrib.get("classname","") for c in cases)
    return records
def coverage(summary):
    a,b=summary["covered_lines"],summary["num_statements"]
    c,d=summary["covered_branches"],summary["num_branches"]
    return dict(statements=dict(covered=a,total=b,percent=100*a/b),
        branches=dict(covered=c,total=d,percent=100*c/d if d else None),
        combined=dict(covered=a+c,total=b+d,percent=100*(a+c)/(b+d)))
def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--formal-index',default='analyze/ESBMC/current.json')
    args=parser.parse_args()
    formal_index=read(args.formal_index)
    selected=formal_index['selected']
    formal_record=formal_index['runs'][selected]
    formal_path=formal_record['results']
    formal=read(formal_path)
    assert formal['version_exit_code']==0 and formal['version'].startswith('ESBMC version 8.8'),formal['version']
    tests={label:junit(label) for label in ["baseline","injected","fixed","fixed-unit"]}
    unit=read("test/coverage/fixed-unit.json")
    domain=next(v for k,v in unit["files"].items() if k.replace("\\","/").endswith("/domain.py"))
    cov=dict(cents=coverage(domain["functions"]["cents"]["summary"]),
        domain_module=coverage(domain["summary"]))
    calls=read("test/results/fixed-unit.amount.json")
    assert len(calls["cases"])==tests["fixed-unit"]["total"]
    assert all(c["status"]=="passed" and c["calls"] for c in calls["cases"])
    write("test/results/amount_cases.json",calls)
    evaluation={}
    for tool in ["Bandit","ESBMC","Pylint"]:
        tp=read(f"analyze/{tool}/true_positive.json");fp=read(f"analyze/{tool}/false_positive.json")
        count=len(tp)+len(fp)
        evaluation[tool]=dict(status="evaluated",selected=count,true_positive=len(tp),false_positive=len(fp),
            false_report_share=len(fp)/count if count else None,
            formula="FP/(TP+FP), selected confirmed reports, not population FPR")
    evaluation["ESBMC"]["scope"]="Only source-derived freight and expiry properties; no whole-program recall claim."
    status=read("analyze/LLM/status.json")
    tp=read("analyze/LLM/true_positive.json");fp=read("analyze/LLM/false_positive.json")
    evaluation["LLM"]=evaluate_rounds(ROOT,status,tp,fp)
    for tool in ["Bandit","Pylint"]:
        evaluation[tool]["raw_counts"]={}
        for version in ["baseline","injected","fixed"]:
            raw=read(f"analyze/{tool}/raw/{version}.json")
            evaluation[tool]["raw_counts"][version]=len(raw["results"] if tool=="Bandit" else raw)
    llm_input=read('analyze/LLM/defect_reviews.json')
    llm_detection=derive_detection(llm_input)
    evaluation['LLM']['injected_rounds']=llm_input['rounds']
    matrix={"defects":{},"scope_note":"ESBMC checks 2 selected roots; INJ-01 is outside its model scope. LLM per-defect statuses come from LLM/defect_reviews.json; round completion is separate from detection."}
    for defect in ["INJ-01","INJ-02","INJ-03"]:
        matrix["defects"][defect]={
            "Bandit":{"status":"missed","raw_report":None},
            "Pylint":{"status":"detected" if defect=="INJ-01" else "missed",
                      "raw_report":"Pylint/raw/injected.json:E0602" if defect=="INJ-01" else None},
            "LLM":llm_detection[defect],
            "ESBMC":{"status":"not_in_scope" if defect=="INJ-01" else "detected",
                     "raw_report":None if defect=="INJ-01" else formal_path.removeprefix('analyze/')}}
    write("analyze/evaluation.json",evaluation)
    write("analyze/detection_matrix.json",matrix)
    summary=dict(tests=tests,coverage=cov,analysis=evaluation,
        formal_provenance=dict(index=args.formal_index,selected=selected,**formal_record),
        formal={r["name"]:r["status"] for r in formal["records"]},
        source="Latest JUnit XML, fixed-unit call observations, coverage JSON and raw analysis records.")
    write("test/results/summary.json",summary)
    write("test/coverage/cents_summary.json",cov["cents"])
    print(json.dumps(dict(tests=tests,coverage=cov),ensure_ascii=False))
if __name__=="__main__": main()
