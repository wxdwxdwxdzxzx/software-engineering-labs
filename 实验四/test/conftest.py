"""Load an explicitly requested snapshot, never an incidental installed package."""

import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
TARGET = Path(os.environ.get("LAB4_TARGET", ROOT / "project")).resolve()
sys.path.insert(0, str(TARGET / "src"))

from marketplace.app import Market
from marketplace.domain import ManualClock


@pytest.fixture
def env(tmp_path):
    clock = ManualClock()
    market = Market(tmp_path / "isolated.sqlite", clock)
    market.auth.provision_admin("lab_admin", "Lab4AdminSafe!")
    tokens = {}
    ids = {}
    for index, name in enumerate(("seller", "buyer", "outsider"), 1):
        phone = f"1380000000{index}"
        ids[name] = market.auth.register(phone, f"lab_{name}", "Lab4UserSafe!", f"演示联系-{name}")
        tokens[name] = market.auth.login(phone, "Lab4UserSafe!")
    tokens["admin"] = market.auth.login("lab_admin", "Lab4AdminSafe!", admin=True)
    category = market.accounts.categories(tokens["seller"])[0]["name"]
    return SimpleNamespace(m=market, clock=clock, t=tokens, ids=ids, category=category)


def pytest_report_header():
    return f"Lab4 explicit target: {TARGET}"
