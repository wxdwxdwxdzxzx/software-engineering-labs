"""Create a new input round without overwriting review status or conclusions."""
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
