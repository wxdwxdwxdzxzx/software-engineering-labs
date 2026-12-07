"""Reproduce snapshot outcomes and verify each selected defect regression."""
from pathlib import Path
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
def main():
    for snapshot in ["baseline","injected","fixed"]:
        r=subprocess.run([sys.executable,"test/run_checks.py","--snapshot",snapshot],cwd=ROOT,check=False)
        assert r.returncode==(0 if snapshot=="fixed" else 1),(snapshot,r.returncode)
    subprocess.run([sys.executable,"test/run_checks.py","--snapshot","fixed","--unit-only"],cwd=ROOT,check=True)
    for path in ["test/verify_repairs.py","test/fuzz/replay_saved.py","test/regenerate_summary.py"]:
        subprocess.run([sys.executable,path],cwd=ROOT,check=True)
if __name__=="__main__":main()
