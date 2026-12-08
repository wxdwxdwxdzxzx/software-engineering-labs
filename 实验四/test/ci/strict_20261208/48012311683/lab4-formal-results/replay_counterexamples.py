"""Map solver assignments to real services and fresh temporary SQLite databases."""
import argparse
import json
import os
from pathlib import Path
import runpy
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def worker(snapshot, solver):
    target = ROOT / ("project" if snapshot == "fixed" else "analyze/fixtures/" + snapshot)
    os.environ["LAB4_TARGET"] = str(target)
    fixture = runpy.run_path(str(ROOT / "test/conftest.py"))["env"].__wrapped__
    helpers = runpy.run_path(str(ROOT / "test/integration/test_trade.py"))
    a = next(r for r in solver["records"] if r["name"] == "injected_freight")["counterexamples"][0]["assignments"]
    b = next(r for r in solver["records"] if r["name"] == "injected_expiry")["counterexamples"][0]["assignments"]
    records = []
    with tempfile.TemporaryDirectory(prefix="lab4-esbmc-replay-") as temp:
        path = Path(temp)
        for label in ["freight", "expiry_private_none", "expiry_public"]:
            directory = path / label
            directory.mkdir()
            e = fixture(directory)
            if label == "freight":
                fee = a["freight_cents"]
                pid = helpers["publish"](e, shipping_fee=f"{fee//100}.{fee%100:02d}")
                rid = helpers["reserve"](e, pid)["id"]
                actual = e.m.delivery.detail(e.t["buyer"], rid)
                expected = fee
                record = dict(target="A", snapshot=snapshot, solver_input=a,
                    real_call="Products.create_draft -> Bookings.reserve -> prepare_order -> Deliveries.detail",
                    expected_freight_cents=expected, actual_freight_cents=actual["freight_cents"],
                    goods_cents=actual["goods_cents"], total_cents=actual["total_cents"],
                    property_holds=actual["freight_cents"] == expected,
                    regression="I05", health_check=e.m.health_check())
            else:
                e.clock.value = b["created_at"]
                pid = helpers["publish"](e)
                rid = helpers["reserve"](e, pid)["id"]
                e.clock.value = b["now"]
                if label == "expiry_private_none":
                    from marketplace.db import product
                    with e.m.store.transaction() as conn:
                        actual_result = e.m.bookings._expire(conn, product(conn, pid), e.clock.now_ms(), None)
                    real_call = "Service._expire(..., only_id=None)"
                else:
                    actual_result = e.m.bookings.expire_reservation(rid)
                    real_call = "Service.expire_reservation(real_rid)"
                with e.m.store.connect() as conn:
                    state = list(conn.execute(
                        "SELECT p.state,r.state,d.phase FROM products p JOIN reservations r "
                        "ON r.product_id=p.id JOIN delivery_orders d ON d.reservation_id=r.id "
                        "WHERE r.id=?", (rid,)).fetchone())
                    deadline = conn.execute("SELECT deadline FROM reservations WHERE id=?", (rid,)).fetchone()[0]
                record = dict(target="B", snapshot=snapshot, solver_input=b,
                    real_call=real_call, real_reservation_id=rid,
                    id_mapping="Symbolic positive current_id is renamed to the generated database ID; equality relations are preserved. Public API passes that ID as only_id; the private replay retains solver None.",
                    created_at=e.clock.now_ms()-86400000, now=e.clock.now_ms(), deadline=deadline,
                    actual_return=actual_result, actual_states=state,
                    expected_states=["已发布", "超时取消", "超时取消"],
                    property_holds=actual_result and state==["已发布", "超时取消", "超时取消"],
                    regression="I06", health_check=e.m.health_check())
                assert deadline == b["deadline"] == b["now"], record
            assert record["health_check"] == "ok"
            assert record["property_holds"] == (snapshot != "injected"), record
            records.append(record)
    return records


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--results", type=Path, default=HERE/"runs/revision_20261207/results.json")
    parser.add_argument("--worker", choices=["baseline", "injected", "fixed"])
    args = parser.parse_args()
    solver = json.loads(args.results.read_text(encoding="utf8"))
    if args.worker:
        print(json.dumps(worker(args.worker, solver), ensure_ascii=False))
        return
    records = []
    for snapshot in ["baseline", "injected", "fixed"]:
        command = [sys.executable, str(Path(__file__).resolve()), "--worker", snapshot,
                   "--results", str(args.results.resolve())]
        p = subprocess.run(command, capture_output=True, text=True, encoding="utf8",
                           env={**os.environ, "PYTHONUTF8": "1"}, check=False)
        (args.results.parent/f"replay-{snapshot}.stdout.txt").write_text(p.stdout, encoding="utf8")
        (args.results.parent/f"replay-{snapshot}.stderr.txt").write_text(p.stderr, encoding="utf8")
        assert p.returncode == 0, p.stdout+p.stderr
        records.extend(json.loads(p.stdout))
    (args.results.parent/"counterexample_replay.json").write_text(
        json.dumps(dict(records=records), ensure_ascii=False, indent=2), encoding="utf8")
    tp = {
        "INJ-02": dict(target="A", finding="Postal paid freight is saved as zero", snapshot="injected",
            solver="runs/revision_20261207/injected_freight.stderr.txt", replay="runs/revision_20261207/counterexample_replay.json",
            regression="I05", classification="true_positive"),
        "INJ-03": dict(target="B", finding="Waiting reservation remains active at its deadline", snapshot="injected",
            solver="runs/revision_20261207/injected_expiry.stderr.txt", replay="runs/revision_20261207/counterexample_replay.json",
            regression="I06", classification="true_positive"),
    }
    for record in tp.values():
        for key in ["solver","replay"]:
            record[key] = record[key].replace("runs/revision_20261207", args.results.resolve().parent.relative_to(HERE).as_posix())
    mapping = json.loads((HERE/"source_mapping.json").read_text(encoding="utf8"))
    for number, (defect, record) in enumerate(tp.items(), 1):
        key = "freight" if record["target"] == "A" else "expiry"
        source = mapping["versions"]["injected"][key]
        record.update(id=f"E-TP-{number:02d}", tool="ESBMC", rule_id=key,
            origin="injected", defect_id=defect, CWE=None, name=record["finding"],
            File=source["file"], Line=source["line"], At=source["source"],
            source_sha256=source["source_sha256"],
            reason="Source-derived property violation confirmed by isolated real-service replay.",
            evidence=[record["solver"], record["replay"], "test/results/repairs-injected.xml"],
            fix_status="fixed")
    (HERE/"true_positive.json").write_text(json.dumps(tp, ensure_ascii=False, indent=2), encoding="utf8")
    (HERE/"false_positive.json").write_text("{}\n", encoding="utf8")
    print("9 real-service replays passed; 2 distinct injected roots confirmed.")


if __name__ == "__main__":
    main()
