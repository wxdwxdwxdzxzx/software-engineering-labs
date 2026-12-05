"""Rebuild the course defect snapshot from the preserved baseline and records."""

import argparse
import hashlib
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        parser.error("Output must be a new directory; existing files are never replaced.")
    shutil.copytree(
        ROOT / "analyze/fixtures/baseline",
        output,
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    records = json.loads((ROOT / "analyze/fixtures/injections.json").read_text(encoding="utf8"))
    for record in records:
        file = output / record["File"]
        text = file.read_text(encoding="utf8")
        assert text.count(record["before"]) == 1, record["id"]
        file.write_text(
            text.replace(record["before"], record["after"]), encoding="utf8", newline="\n"
        )
    expected = json.loads(
        (ROOT / "analyze/fixtures/injected_source_hashes.json").read_text(encoding="utf8")
    )
    for rel, sha in expected.items():
        assert hashlib.sha256((output / rel).read_bytes()).hexdigest() == sha, rel
    print("Rebuilt snapshot and verified", len(expected), "file hashes:", output)


if __name__ == "__main__":
    main()
