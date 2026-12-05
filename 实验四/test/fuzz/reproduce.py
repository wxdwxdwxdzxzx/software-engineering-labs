"""Replay one original crash without Atheris, against an explicit source snapshot."""

import argparse
import hashlib
import sys
from decimal import Decimal
from pathlib import Path

parser = argparse.ArgumentParser()
parser.add_argument("--target", type=Path, required=True)
parser.add_argument("input", type=Path)
args = parser.parse_args()
sys.path.insert(0, str(args.target.resolve() / "src"))
from marketplace.domain import BusinessError, cents

data = args.input.read_bytes()
print("input_sha256:", hashlib.sha256(data).hexdigest())
print("target:", Path(sys.modules["marketplace.domain"].__file__).resolve())
print("input:", repr(data))
try:
    value = cents(data.decode("latin1"), allow_zero=True)
except BusinessError as exc:
    print("Expected business rejection:", str(exc))
else:
    assert Decimal(value) / 100 == Decimal(data.decode("latin1")), (
        "accepted fractional cent after rounding"
    )
    print("Accepted exact cents:", value)
