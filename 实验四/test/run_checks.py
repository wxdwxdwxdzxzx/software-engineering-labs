"""Run the same suite against an explicit snapshot and preserve real exit codes."""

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
    parser.add_argument("--snapshot", choices=["baseline", "injected", "fixed"], default="fixed")
    parser.add_argument("--unit-only", action="store_true")
    args = parser.parse_args()
    target = ROOT / ("project" if args.snapshot == "fixed" else "analyze/fixtures/" + args.snapshot)
    label = args.snapshot + ("-unit" if args.unit_only else "")
    env = {**os.environ, "PYTHONUTF8": "1", "LAB4_TARGET": str(target.resolve()),
           "LAB4_SNAPSHOT": args.snapshot,
           "LAB4_AMOUNT_OUTPUT": str(ROOT / f"test/results/{label}.amount.json")}
    (ROOT / "test/results").mkdir(parents=True, exist_ok=True)
    (ROOT / "test/coverage").mkdir(parents=True, exist_ok=True)
    paths = ["test/unit"] if args.unit_only else ["test/unit", "test/integration"]
    command = [
        sys.executable,
        "-m",
        "pytest",
        *paths,
        "-v",
        "--junitxml=test/results/" + label + ".xml",
        "--cov=marketplace.domain" if args.unit_only else "--cov=marketplace",
        "--cov-branch",
        "--cov-report=json:test/coverage/" + label + ".json",
        "--cov-report=xml:test/coverage/" + label + ".xml",
        "--cov-report=term",
    ]
    if args.snapshot != "fixed" and not args.unit_only:
        command += ["-k", "not N01 and not N02"]
    result = subprocess.run(
        command, cwd=ROOT, env=env, capture_output=True, text=True, encoding="utf8"
    )
    (ROOT / "test/results").mkdir(exist_ok=True)
    (ROOT / f"test/results/{label}.txt").write_text(result.stdout + result.stderr, encoding="utf8")
    meta = dict(
        snapshot=args.snapshot,
        target=str(target.resolve()),
        command=command,
        exit_code=result.returncode,
        python=sys.version,
        pytest=importlib.metadata.version("pytest"),
        coverage=importlib.metadata.version("coverage"),
    )
    (ROOT / f"test/results/{label}.meta.json").write_text(
        json.dumps(meta, indent=2), encoding="utf8"
    )
    print("\n".join(result.stdout.splitlines()[-7:]))
    return result.returncode


if __name__ == "__main__":
    raise SystemExit(main())
