"""Reproduce snapshot outcomes and verify each selected defect regression."""
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
import json
from junit_identity import read_cases
ROOT=Path(__file__).resolve().parents[1]

def validate(snapshot):
    cases=read_cases(ROOT/f"test/results/{snapshot}.xml")
    specification=json.loads((ROOT/'test/expected_cases.json').read_text(encoding='utf8'))[snapshot]
    assert set(cases)==set(specification['identities']), dict(snapshot=snapshot,
        missing=sorted(set(specification['identities'])-set(cases)),unexpected=sorted(set(cases)-set(specification['identities'])))
    expected=set(specification['failures'])
    actual={key for key,c in cases.items() if c.find("failure") is not None}
    assert actual==expected,dict(snapshot=snapshot,unexpected=list(actual-expected),missing=list(expected-actual))
def main():
    for snapshot in ["baseline","injected","fixed"]:
        r=subprocess.run([sys.executable,"test/run_checks.py","--snapshot",snapshot],cwd=ROOT,check=False)
        assert r.returncode==(0 if snapshot=="fixed" else 1),(snapshot,r.returncode)
        validate(snapshot)
    subprocess.run([sys.executable,"test/run_checks.py","--snapshot","fixed","--unit-only"],cwd=ROOT,check=True)
    for path in ["test/verify_repairs.py","test/validate_repair_mapping.py","test/validate_metadata.py","test/fuzz/replay_saved.py","test/regenerate_summary.py","test/validate_evidence.py"]:
        subprocess.run([sys.executable,path],cwd=ROOT,check=True)
if __name__=="__main__":main()
