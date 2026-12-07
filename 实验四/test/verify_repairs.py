"""Check each JUnit regression; reject collection errors, skips and xfail."""
import json
import os
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET
ROOT = Path(__file__).resolve().parents[1]
CASES = {
 "BASE-01": "test/unit/test_amount.py::test_rejected_amount[U-32-BASE01-context-rounding]",
 "INJ-01": "test/unit/test_amount.py::test_rejected_amount[U-20-text]",
 "INJ-02": "test/integration/test_trade.py::test_I05_freight_snapshot_matches_listing",
 "INJ-03": "test/integration/test_trade.py::test_I06_expiry_at_exact_deadline",
}
EXPECTED = {
 "baseline": {"BASE-01": "failed", "INJ-01": "passed", "INJ-02": "passed", "INJ-03": "passed"},
 "injected": {key: "failed" for key in CASES},
 "fixed": {key: "passed" for key in CASES},
}
def parse_cases(path):
 root = ET.parse(path).getroot()
 cases = list(root.iter("testcase"))
 assert len(cases) == 4, f"Expected 4 collected cases: {path}"
 assert not list(root.iter("error")), f"Collection/setup/runtime error: {path}"
 assert not list(root.iter("skipped")), f"Skip or xfail: {path}"
 assert not any(p.attrib.get("name") == "lab4_xfail_marker" for p in root.iter("property")), "xfail marker"
 records = {}
 for defect, nodeid in CASES.items():
  found = [case for case in cases if case.attrib["name"] == nodeid.split("::")[-1]]
  assert len(found) == 1, (defect, found)
  failure = found[0].find("failure")
  records[defect] = dict(test_id=nodeid, status="failed" if failure is not None else "passed",
    failure_type=failure.attrib.get("type") if failure is not None else None,
    failure_message=failure.attrib.get("message") if failure is not None else None)
 return records
def main():
 out = ROOT / "test/results"
 out.mkdir(parents=True, exist_ok=True)
 records = {}
 for version in EXPECTED:
  target = ROOT / ("project" if version == "fixed" else "analyze/fixtures/" + version)
  command = [sys.executable, "-m", "pytest", *CASES.values(), "-v",
    f"--junitxml=test/results/repairs-{version}.xml"]
  env = {**os.environ, "PYTHONUTF8": "1", "LAB4_TARGET": str(target), "LAB4_SNAPSHOT": version}
  env.pop("LAB4_AMOUNT_OUTPUT", None)
  result = subprocess.run(command, cwd=ROOT, env=env, capture_output=True,
    text=True, encoding="utf8", check=False)
  (out / f"repairs-{version}.txt").write_text(result.stdout + result.stderr, encoding="utf8")
  actual = parse_cases(out / f"repairs-{version}.xml")
  assert {key: value["status"] for key, value in actual.items()} == EXPECTED[version], actual
  assert result.returncode == (0 if version == "fixed" else 1), result.returncode
  records[version] = dict(command=command, exit_code=result.returncode, cases=actual,
    expected=EXPECTED[version], log=f"repairs-{version}.txt")
  print(version, {key: value["status"] for key, value in actual.items()})
 (out / "repairs.json").write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf8")
if __name__ == "__main__":
 main()
