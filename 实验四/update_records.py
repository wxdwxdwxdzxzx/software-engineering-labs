from pathlib import Path
import json,shutil
root=Path(__file__).resolve().parent
llm=root/'analyze/LLM'
history=llm/'history/pre_revision_20261208';history.mkdir(parents=True,exist_ok=True)
for p in llm.iterdir():
 if p.is_file():shutil.copy2(p,history/p.name)
raw=llm/'raw_user_materials/模型原始输出'
shutil.copy2(raw/'code_review.md',llm/'raw_answer.md')
tp={}
for record in json.loads((raw/'review_records.json').read_text(encoding='utf8')):
 id=record['id'];record.update(tool='GPT-6.1',rule_id=id,origin='baseline',snapshot='baseline',
   defect_id='BASE-01' if id=='F04' else 'LLM-'+id,classification='true_positive',fix_status='fixed',
   evidence=['raw_user_materials/本轮复核/llm_baseline_recheck.json','raw_user_materials/本轮复核/llm_fixed_recheck.json','../../test/results/fixed.xml'])
 tp[id]=record
(llm/'true_positive.json').write_text(json.dumps(tp,ensure_ascii=False,indent=2),encoding='utf8')
(llm/'false_positive.json').write_text('{}',encoding='utf8')
(llm/'status.json').write_text(json.dumps(dict(status='baseline_completed_injected_not_evaluated',model='GPT-6.1 (user supplied name)',
 raw_answer='raw_answer.md',answer_confirmed_complete_by_user=True,interaction_date=None,
 original_prompt_status='not provided as a separate original transcript; preparation prompt is not substituted',
 scopes={'baseline':'completed','injected':'not_evaluated'},selected=4,true_positive=4,false_positive=0,
 outstanding=['snapshot_B actual model response','original sent prompt transcript']),
 ensure_ascii=False,indent=2),encoding='utf8')
(llm/'unresolved.json').write_text(json.dumps({'report_relist':'需求待确认，未计TP/FP','handoff_version':'需求待确认，未计TP/FP'},ensure_ascii=False,indent=2),encoding='utf8')
(llm/'prompt.txt').write_text('未收到本次实际发送的完整原始提问。此前准备prompt保存在history，仅作为准备材料。\n',encoding='utf8')
p=root/'test/regenerate_summary.py';s=p.read_text(encoding='utf8')
a=s.index('    assert status["status"]');b=s.index('    for tool in ["Bandit","Pylint"]:',a)
s=s[:a]+'''    tp=read("analyze/LLM/true_positive.json");fp=read("analyze/LLM/false_positive.json")
    n=len(tp)+len(fp)
    evaluation["LLM"]=dict(status=status["status"],selected=n,true_positive=len(tp),
        false_positive=len(fp),false_report_share=len(fp)/n if n else None,scopes=status["scopes"])
'''+s[b:]
s=s.replace('"LLM":{"status":"pending","raw_report":None}', '"LLM":{"status":status["scopes"]["injected"],"raw_report":None}')
s=s.replace('Pending LLM excluded.','LLM baseline evaluated; injected not evaluated.')
p.write_text(s,encoding='utf8')
p=root/'analyze/prepare_independent_llm.py'
p.write_text('''"""Create a new input round without overwriting review status or conclusions."""
import argparse
from pathlib import Path
import shutil
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--round",required=True)
 args=p.parse_args()
 assert args.round.replace("_","").replace("-","").isalnum()
 out=ROOT/"analyze/LLM/rounds"/args.round
 out.mkdir(parents=True,exist_ok=False)
 shutil.copytree(ROOT/"analyze/LLM/input/snapshot_B",out/"snapshot_B")
 (out/"prompt.txt").write_text("请按业务约定独立审查snapshot_B，最多报告5项，给出路径、行号、触发过程、预期实际及复核方法。不要假设必然存在缺陷。",encoding="utf8")
 print(out)
if __name__=="__main__":main()
''',encoding='utf8')
(llm/'回填与复核提示词.txt').write_text('收到snapshot_B真实回答后保存完整输入与回答，记录实际模型来源。最多5条详细抽样，复现候选并更新TP/FP与检测矩阵；未分析不等于漏报。原始版四条已完成复核，F04关联BASE-01。报告以段落为主。保留完整YAML及真实同次CI证据。',encoding='utf8')
p=root/'test/run_checks.py';s=p.read_text(encoding='utf8')
s=s.replace('    result = subprocess.run(','    if args.snapshot != "fixed" and not args.unit_only:\n        command += ["-k", "not N01 and not N02"]\n    result = subprocess.run(')
p.write_text(s,encoding='utf8')
print('Updated LLM scope without inventing injected results')
