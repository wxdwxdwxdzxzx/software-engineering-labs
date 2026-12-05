"""Run bounded Atheris experiments; retain generated failures and replays."""

import hashlib
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = HERE / "results"


def execute(label, command, timeout=100):
    result = subprocess.run(
        command,
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf8",
        errors="replace",
        timeout=timeout,
        env={**os.environ, "PYTHONUTF8": "1"},
    )
    (OUT / (label + ".txt")).write_text(result.stdout + result.stderr, encoding="utf8")
    return dict(command=command, exit_code=result.returncode, log="results/" + label + ".txt")


def main():
    OUT.mkdir(exist_ok=True)
    crash_root = HERE / "crash"
    crash_root.mkdir(exist_ok=True)
    metadata = dict(
        tool="Atheris",
        version=importlib.metadata.version("atheris"),
        python=sys.version,
        input_encoding="latin1",
        seed=241220020,
        oracle="If accepted, integer cents / 100 must equal the exact Decimal input.",
        max_length=128,
        runs={},
        failures=[],
    )
    work = ROOT / ".local/fuzz-work"
    work.mkdir(parents=True, exist_ok=True)
    targets = {
        v: ROOT / ("project" if v == "fixed" else "analyze/fixtures/" + v)
        for v in ["baseline", "injected", "fixed"]
    }
    for version in ["baseline", "injected"]:
        dest = crash_root / version
        dest.mkdir(exist_ok=True)
        run_dir = Path(tempfile.mkdtemp(prefix=version + "-", dir=work))
        corpus = run_dir / "corpus"
        corpus.mkdir()
        discovery = run_dir / "discovery"
        discovery.mkdir()
        for p in (HERE / "corpus").iterdir():
            shutil.copy2(p, corpus / p.name)
        # Before mutation, every seed must run without an unexpected exception.
        for p in (HERE / "corpus").iterdir():
            entry = execute(
                version + "-seed-" + p.name,
                [
                    sys.executable,
                    str(HERE / "reproduce.py"),
                    "--target",
                    str(targets[version]),
                    str(p),
                ],
            )
            assert entry["exit_code"] == 0, entry
        cmd = [
            sys.executable,
            str(HERE / "fuzz_amount.py"),
            "--target",
            str(targets[version]),
            str(corpus),
            "-seed=241220020",
            "-max_len=128",
            "-max_total_time=45",
            "-artifact_prefix=" + str(discovery) + "/",
            "-timeout=5",
            "-rss_limit_mb=512",
        ]
        entry = execute(version + "-discovery", cmd)
        originals = sorted(discovery.glob("crash-*"))
        assert entry["exit_code"] != 0 and originals, "No generated failure; inspect discovery log."
        original = dest / originals[0].name
        shutil.copy2(originals[0], original)
        minimized = dest / "minimized.bin"
        if original.stat().st_size == 0:
            shutil.copy2(original, minimized)
            (OUT / (version + "-minimize.txt")).write_text(
                "The discovered input is empty (0 bytes), so no shorter byte string exists.\n",
                encoding="utf8",
            )
            minimization = dict(
                command=[],
                exit_code=0,
                log="results/" + version + "-minimize.txt",
                note="Already minimal: the discovered input is empty.",
            )
        else:
            produced = discovery / "minimized.bin"
            minimization = execute(
                version + "-minimize",
                [
                    sys.executable,
                    str(HERE / "fuzz_amount.py"),
                    "--target",
                    str(targets[version]),
                    "-minimize_crash=1",
                    "-max_total_time=15",
                    "-exact_artifact_path=" + str(produced),
                    str(original),
                ],
                timeout=75,
            )
            assert produced.exists(), "Minimization did not produce an input; inspect log."
            shutil.copy2(produced, minimized)
        replay = execute(
            version + "-replay-before",
            [
                sys.executable,
                str(HERE / "reproduce.py"),
                "--target",
                str(targets[version]),
                str(original),
            ],
        )
        after = execute(
            version + "-replay-fixed",
            [
                sys.executable,
                str(HERE / "reproduce.py"),
                "--target",
                str(targets["fixed"]),
                str(original),
            ],
        )
        minimized_before = execute(
            version + "-minimized-before",
            [
                sys.executable,
                str(HERE / "reproduce.py"),
                "--target",
                str(targets[version]),
                str(minimized),
            ],
        )
        minimized_after = execute(
            version + "-minimized-fixed",
            [
                sys.executable,
                str(HERE / "reproduce.py"),
                "--target",
                str(targets["fixed"]),
                str(minimized),
            ],
        )
        assert replay["exit_code"] != 0 and minimized_before["exit_code"] != 0
        assert after["exit_code"] == 0 and minimized_after["exit_code"] == 0
        metadata["runs"][version] = entry
        metadata["failures"].append(
            dict(
                snapshot=version,
                original=original.relative_to(HERE).as_posix(),
                sha256=hashlib.sha256(original.read_bytes()).hexdigest(),
                bytes=len(original.read_bytes()),
                minimized=minimized.relative_to(HERE).as_posix(),
                minimized_sha256=hashlib.sha256(minimized.read_bytes()).hexdigest(),
                failure_kind="specification assertion"
                if version == "baseline"
                else "uncaught Python NameError",
                minimization=minimization,
                replay_before=replay,
                replay_fixed=after,
                minimized_before=minimized_before,
                minimized_fixed=minimized_after,
            )
        )
    corpus = Path(tempfile.mkdtemp(prefix="fixed-", dir=work))
    for p in (HERE / "corpus").iterdir():
        shutil.copy2(p, corpus / p.name)
    for p in crash_root.rglob("crash-*"):
        shutil.copy2(p, corpus / p.name)
    regression = execute(
        "fixed-regression",
        [
            sys.executable,
            str(HERE / "fuzz_amount.py"),
            "--target",
            str(targets["fixed"]),
            str(corpus),
            "-seed=241220020",
            "-max_len=128",
            "-runs=100000",
            "-max_total_time=30",
            "-timeout=5",
            "-rss_limit_mb=512",
        ],
    )
    assert regression["exit_code"] == 0, regression
    metadata["runs"]["fixed"] = regression
    (OUT / "experiment.json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(
        "Generated failures:",
        [(x["snapshot"], x["bytes"], x["sha256"]) for x in metadata["failures"]],
    )
    print("Fixed bounded regression completed without an unexpected failure.")


if __name__ == "__main__":
    main()
