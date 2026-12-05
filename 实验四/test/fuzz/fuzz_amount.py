"""Atheris target: real cents implementation and an exact-value specification."""
import argparse
from decimal import Decimal
from pathlib import Path
import sys

import atheris

parser = argparse.ArgumentParser()
parser.add_argument('--target', required=True, type=Path)
known, engine_args = parser.parse_known_args()
sys.path.insert(0, str(known.target.resolve() / 'src'))
with atheris.instrument_imports():
    from marketplace.domain import BusinessError, cents


@atheris.instrument_func
def TestOneInput(data):
    # Latin-1 is total, so malformed UTF-8 never creates a harness decoding error.
    text = data.decode('latin1')
    try:
        value = cents(text, allow_zero=True)
    except BusinessError:
        return
    # Decimal comparison is exact; dividing small integer cents by 100 is exact.
    assert Decimal(value) / 100 == Decimal(text), 'accepted fractional cent after rounding'


atheris.Setup([sys.argv[0], *engine_args], TestOneInput)
atheris.Fuzz()
