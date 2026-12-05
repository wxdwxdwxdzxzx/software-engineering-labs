"""Replay four independent defect regressions, preserving expected failures."""

import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SELECTED = [
    "test/unit/test_amount.py::test_rejected_amount[U-32-BASE01-context-rounding]",
    "test/unit/test_amount.py::test_rejected_amount[U-20-text]",
    "test/integration/test_trade.py::test_I05_freight_snapshot_matches_listing",
    "test/integration/test_trade.py::test_I06_expiry_at_exact_deadline",
]


def main():
    records = {}
    for version in ["baseline", "injected", "fixed"]:
        target = ROOT / ("project" if version == "fixed" else "analyze/fixtures/" + version)
        command = [
            sys.executable,
            "-m",
            "pytest",
            *SELECTED,
            "-v",
            "--junitxml=test/results/repairs-" + version + ".xml",
        ]
        result = subprocess.run(
            command,
            cwd=ROOT,
            env={**os.environ, "PYTHONUTF8": "1", "LAB4_TARGET": str(target)},
            capture_output=True,
            text=True,
            encoding="utf8",
            check=False,
        )
        (ROOT / f"test/results/repairs-{version}.txt").write_text(
            result.stdout + result.stderr, encoding="utf8"
        )
        records[version] = dict(
            command=command, exit_code=result.returncode, log=f"repairs-{version}.txt"
        )
        assert result.returncode == (0 if version == "fixed" else 1), records[version]
        print(version, "\n".join(result.stdout.splitlines()[-2:]))
    (ROOT / "test/results/repairs.json").write_text(json.dumps(records, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
