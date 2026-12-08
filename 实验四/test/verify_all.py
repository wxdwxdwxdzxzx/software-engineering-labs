"""Reproduce snapshot outcomes and verify each selected defect regression."""
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]

def validate(snapshot):
    root=ET.parse(ROOT/f"test/results/{snapshot}.xml").getroot()
    cases=list(root.iter("testcase"))
    assert len(cases)==(61 if snapshot=="fixed" else 59)
    assert not list(root.iter("error")) and not list(root.iter("skipped"))
    assert not any(p.attrib.get("name")=="lab4_xfail_marker" for p in root.iter("property"))
    old=ET.parse(ROOT/f"test/history/pre_revision_20261208/results/{snapshot}.xml")
    expected={c.attrib["name"] for c in old.iter("testcase") if c.find("failure") is not None}
    if snapshot!="fixed":
        expected.update(["test_N05_legacy[agree]","test_N06_draft_delete[True-False]",
            "test_N06_draft_delete[True-True]","test_N08_place_region_edit[22]","test_N08_place_region_edit[40]"])
        if snapshot=="injected":expected.add("test_N05_legacy[timeout]")
    actual={c.attrib["name"] for c in cases if c.find("failure") is not None}
    assert actual==expected,dict(snapshot=snapshot,unexpected=list(actual-expected),missing=list(expected-actual))
def main():
    for snapshot in ["baseline","injected","fixed"]:
        r=subprocess.run([sys.executable,"test/run_checks.py","--snapshot",snapshot],cwd=ROOT,check=False)
        assert r.returncode==(0 if snapshot=="fixed" else 1),(snapshot,r.returncode)
        validate(snapshot)
    subprocess.run([sys.executable,"test/run_checks.py","--snapshot","fixed","--unit-only"],cwd=ROOT,check=True)
    for path in ["test/verify_repairs.py","test/fuzz/replay_saved.py","test/regenerate_summary.py"]:
        subprocess.run([sys.executable,path],cwd=ROOT,check=True)
if __name__=="__main__":main()
