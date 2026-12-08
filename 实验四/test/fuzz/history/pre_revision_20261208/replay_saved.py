"""Recheck saved original/minimal failures; distinguish target exceptions from harness errors."""
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
def main():
    out=HERE/"runs/revision_20261207/saved_replays"
    out.mkdir(parents=True,exist_ok=True)
    records=[]
    for snapshot in ["baseline","injected"]:
        paths=[*sorted((HERE/"crash"/snapshot).glob("crash-*")),HERE/"crash"/snapshot/"minimized.bin"]
        assert paths
        for index,p in enumerate(paths):
            for version in [snapshot,"fixed"]:
                target=ROOT/("project" if version=="fixed" else "analyze/fixtures/"+version)
                command=[sys.executable,str(HERE/"reproduce.py"),"--target",str(target),str(p)]
                r=subprocess.run(command,capture_output=True,text=True,encoding="utf8",check=False,
                    env={**os.environ,"PYTHONUTF8":"1"})
                text=r.stdout+r.stderr
                label=f"{snapshot}-{index}-{version}"
                (out/(label+".txt")).write_text(text,encoding="utf8")
                if version=="fixed":
                    assert r.returncode==0 and "Expected business rejection:" in text,text
                    outcome="expected_business_rejection"
                elif version=="baseline":
                    assert r.returncode==1 and "AssertionError: accepted fractional cent after rounding" in text,text
                    outcome="specification_assertion"
                else:
                    assert r.returncode==1 and "NameError: name 'error' is not defined" in text and "domain.py" in text,text
                    outcome="uncaught_NameError"
                assert str((target/"src/marketplace/domain.py").resolve()) in text
                records.append(dict(snapshot=version,input=p.relative_to(HERE).as_posix(),
                    sha256=hashlib.sha256(p.read_bytes()).hexdigest(),command=command,
                    exit_code=r.returncode,outcome=outcome,log=label+".txt"))
    (out/"results.json").write_text(json.dumps(dict(records=records),ensure_ascii=False,indent=2),encoding="utf8")
    print(len(records),"saved-input replays validated")
if __name__=="__main__":main()
