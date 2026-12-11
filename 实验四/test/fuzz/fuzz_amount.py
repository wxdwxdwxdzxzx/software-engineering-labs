#!/usr/bin/env python3
"""Atheris target: real cents implementation and an exact-value specification."""

import argparse
import os
import sys
from decimal import Decimal
from pathlib import Path

import atheris

parser = argparse.ArgumentParser()
parser.add_argument("--target", default=os.environ.get("LAB4_FUZZ_TARGET"), type=Path)
known, engine_args = parser.parse_known_args()
if known.target is None:
    parser.error("--target is required")
# libFuzzer re-executes argv[0] while minimizing. Keep the selected snapshot
# across that child process without passing project flags to libFuzzer.
os.environ["LAB4_FUZZ_TARGET"] = str(known.target.resolve())
sys.path.insert(0, str(known.target.resolve() / "src"))
with atheris.instrument_imports():
    from marketplace.domain import BusinessError, cents


@atheris.instrument_func
def TestOneInput(data):
    # Latin-1 is total, so malformed UTF-8 never creates a harness decoding error.
    text = data.decode("latin1")
    try:
        value = cents(text, allow_zero=True)
    except BusinessError:
        return
    # Decimal comparison is exact; dividing small integer cents by 100 is exact.
    assert Decimal(value) / 100 == Decimal(text), "accepted fractional cent after rounding"


atheris.Setup([sys.argv[0], *engine_args], TestOneInput)
atheris.Fuzz()
