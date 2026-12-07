"""Load an explicitly requested snapshot, never an incidental installed package."""

import json
import os
import sys
from decimal import getcontext
from pathlib import Path
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
TARGET = Path(os.environ.get("LAB4_TARGET", ROOT / "project")).resolve()
sys.path.insert(0, str(TARGET / "src"))

from marketplace.app import Market
from marketplace.domain import ManualClock, cents

AMOUNT_RECORDS = {}


@pytest.fixture
def amount_observer(request):
    record = dict(snapshot=os.environ.get("LAB4_SNAPSHOT", "fixed"),
                  test_id=request.node.nodeid, source=str(TARGET / "src/marketplace/domain.py"),
                  calls=[])
    if hasattr(request.node, "callspec") and "expected" in request.node.callspec.params:
        record["expected"] = {"return_value": request.node.callspec.params["expected"]}
    elif "U36" in request.node.name:
        record["expected"] = {"return_value": 99999999, "caller_precision_after": 6}
    else:
        record["expected"] = {"exception_type": "BusinessError"}
    AMOUNT_RECORDS[request.node.nodeid] = record

    def observe(value, *, allow_zero=False):
        call = dict(input=value, input_type=type(value).__name__, allow_zero=allow_zero,
                    decimal_precision_before=getcontext().prec)
        record["calls"].append(call)
        try:
            result = cents(value, allow_zero=allow_zero)
        except Exception as exc:
            call["actual"] = dict(return_value=None, exception_type=type(exc).__name__,
                                  exception_message=str(exc))
            raise
        else:
            call["actual"] = dict(return_value=result, exception_type=None)
            return result
        finally:
            call["decimal_precision_after"] = getcontext().prec
    return observe


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    report = (yield).get_result()
    if report.when == "call" and item.nodeid in AMOUNT_RECORDS:
        record = AMOUNT_RECORDS[item.nodeid]
        record["status"] = ("xfail" if report.skipped else "xpass") if hasattr(report, "wasxfail") else report.outcome
        if len(record["calls"]) == 1:
            record["actual"] = record["calls"][0]["actual"]
    if report.when == "call" and item.get_closest_marker("xfail") is not None:
        item.user_properties.append(("lab4_xfail_marker", "true"))


def pytest_sessionfinish(session, exitstatus):
    output = os.environ.get("LAB4_AMOUNT_OUTPUT")
    if output:
        target = Path(output)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(json.dumps(dict(snapshot=os.environ.get("LAB4_SNAPSHOT", "fixed"),
            pytest_exit_code=int(exitstatus), cases=list(AMOUNT_RECORDS.values())),
            ensure_ascii=False, indent=2), encoding="utf8")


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
