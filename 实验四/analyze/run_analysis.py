"""Scan the explicitly selected snapshot; retain command, exit status and stderr."""

import argparse
import importlib.metadata
import json
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=["baseline", "injected", "fixed"])
    args = parser.parse_args()
    target = ROOT / ("project" if args.version == "fixed" else f"analyze/fixtures/{args.version}")
    env = {**os.environ, "PYTHONUTF8": "1", "PYTHONPATH": str(target / "src")}
    for tool, package, options in [
        (
            "Bandit",
            "bandit",
            [
                "-r",
                "src/marketplace",
                "-c",
                str(ROOT / "analyze/Bandit/config/bandit.yaml"),
                "-f",
                "json",
            ],
        ),
        (
            "Pylint",
            "pylint",
            [
                "src/marketplace",
                "--rcfile=" + str(ROOT / "analyze/Pylint/config/pylintrc"),
                "--output-format=json",
                "--reports=no",
            ],
        ),
    ]:
        command = [sys.executable, "-m", package, *options]
        result = subprocess.run(
            command, cwd=target, env=env, capture_output=True, text=True, encoding="utf-8"
        )
        out = ROOT / "analyze" / tool / "raw"
        (out / f"{args.version}.json").write_text(result.stdout, encoding="utf8")
        (out / f"{args.version}.stderr.txt").write_text(result.stderr, encoding="utf8")
        data = json.loads(result.stdout)
        if tool == "Bandit":
            assert not data["errors"], data["errors"]
            count = len(data["results"])
            assert result.returncode in (0, 1), result.returncode
        else:
            assert not result.returncode & 33, (result.returncode, result.stderr)
            count = len(data)
        meta = {
            "command": command,
            "cwd": str(target),
            "snapshot": args.version,
            "python": sys.version,
            "version": importlib.metadata.version(package),
            "exit_code": result.returncode,
            "reports": count,
            "scan_path": "src/marketplace",
        }
        (out / f"{args.version}.meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf8"
        )
        print(tool, args.version, "exit", result.returncode, "reports", count)


if __name__ == "__main__":
    main()
