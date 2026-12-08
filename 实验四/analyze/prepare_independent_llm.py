"""Create a new input round without overwriting review status or conclusions."""
import argparse
from pathlib import Path
import shutil
import json
import hashlib
ROOT=Path(__file__).resolve().parents[1]
def main():
 p=argparse.ArgumentParser()
 p.add_argument("--round",required=True)
 args=p.parse_args()
 assert args.round.replace("_","").replace("-","").isalnum()
 out=ROOT/"analyze/LLM/rounds"/args.round
 out.mkdir(parents=True,exist_ok=False)
 source=out/'snapshot_B/src/marketplace'
 shutil.copytree(ROOT/"analyze/LLM/input/snapshot_B",source)
 # The original prompt is archived separately without changes. Here remove only
 # pasted Markdown escapes to make a new, readable input, not a fake transcript.
 prompt=(ROOT/'analyze/LLM/prompt.txt').read_text(encoding='utf8').replace('\\','')
 prompt+='\n\n本次只审查 snapshot_B 中的源码。该目录为独立快照，源码身份见 source_identity.json；不要假设一定存在缺陷。请按上述业务约定、证据要求及最多5项限制独立分析。\n'
 (out/"prompt.txt").write_text(prompt,encoding="utf8")
 for name in ['run.py','pyproject.toml']:
  path=ROOT/'analyze/fixtures/baseline'/name
  if path.exists():shutil.copy2(path,out/'snapshot_B'/name)
 files={p.relative_to(out).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in source.rglob('*.py')}
 (out/'source_identity.json').write_text(json.dumps(dict(snapshot='snapshot_B',files=files),ensure_ascii=False,indent=2),encoding='utf8')
 (out/'README.txt').write_text('将 prompt.txt 与 snapshot_B 源码一并提交给独立模型。源码包包含完整业务模块；入口为 python -m marketplace，依赖 Python 3.12 与 Pillow。所有运行仅使用临时数据库。此包不包含其他工具的结论、补丁或候选缺陷清单。原始分析与本次新提问分别归档。',encoding='utf8')
 print(out)
if __name__=="__main__":main()
