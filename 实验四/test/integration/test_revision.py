"""Startup, synthetic historical data and object lifecycle regressions."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import os
import subprocess
import sys
import threading
import time

import pytest
from marketplace.app import Market
from marketplace.auth import Auth
from marketplace.db import Store, SCHEMA
from marketplace.domain import ManualClock, DAY_MS, BusinessError
from test_trade import photo


def check_store(store):
    with store.connect() as c:
        assert c.execute("PRAGMA user_version").fetchone()[0] == 5
        assert c.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        assert not c.execute("PRAGMA foreign_key_check").fetchall()
        assert "review_reason" in {r[1] for r in c.execute("PRAGMA table_info(products)")}
        assert c.execute("SELECT 1 FROM sqlite_master WHERE name='delivery_orders'").fetchone()


def test_N01_concurrent_threads(tmp_path):
    barrier = threading.Barrier(4)
    def start(_):
        barrier.wait()
        return Market(tmp_path/"cold.sqlite").store
    with ThreadPoolExecutor(max_workers=4) as pool:
        stores = list(pool.map(start, range(4)))
    for store in stores: check_store(store)
    check_store(Market(tmp_path/"cold.sqlite").store)


def test_N02_independent_processes(tmp_path):
    code = """import sys,time
from pathlib import Path
sys.path.insert(0,sys.argv[1])
from marketplace.app import Market
Path(sys.argv[4]).touch()
deadline=time.monotonic()+45
while not Path(sys.argv[3]).exists():
    if time.monotonic()>=deadline: raise TimeoutError('parent did not release gate')
    time.sleep(.01)
m=Market(sys.argv[2])
assert m.health_check()=='ok'
"""
    import marketplace
    gate=tmp_path/"go"
    processes=[]
    ready=[tmp_path/f"ready-{i}" for i in range(4)]
    try:
        for marker in ready:
            processes.append(subprocess.Popen([sys.executable,"-c",code,
                str(Path(marketplace.__file__).parents[1]),str(tmp_path/"process.sqlite"),str(gate),str(marker)],
                stdout=subprocess.PIPE,stderr=subprocess.PIPE,env={**os.environ,"PYTHONUTF8":"1"}))
        deadline=time.monotonic()+30
        while not all(marker.exists() for marker in ready):
            assert all(p.poll() is None for p in processes), 'child exited before all processes were ready'
            if time.monotonic()>=deadline: raise TimeoutError('not all four processes became ready')
            time.sleep(.01)
        gate.touch()
        deadline=time.monotonic()+60
        for process in processes:
            out,err=process.communicate(timeout=max(.01,deadline-time.monotonic()))
            assert process.returncode==0,(out,err)
    finally:
        # Stop every child even if creation, readiness or communicate failed.
        for process in processes:
            if process.poll() is None: process.terminate()
        for process in processes:
            try: process.wait(timeout=5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait(timeout=5)
            finally:
                for pipe in (process.stdout,process.stderr):
                    if pipe is not None: pipe.close()
    check_store(Market(tmp_path/"process.sqlite").store)


def test_N03_reopen_existing(env):
    pid=env.m.products.create_draft(env.t["seller"])["id"]
    reopened=Market(env.m.store.path,env.clock)
    check_store(reopened.store)
    token=reopened.auth.login("13800000001","Lab4UserSafe!")
    assert reopened.queries.detail(token,pid)["id"]==pid


def test_N04_failed_migration_recovers(tmp_path, monkeypatch):
    from marketplace import migration5
    original=migration5.upgrade
    def fail(c):
        c.execute("CREATE TABLE should_rollback(x)")
        raise RuntimeError("controlled migration failure")
    monkeypatch.setattr(migration5,"upgrade",fail)
    path=tmp_path/"recover.sqlite"
    with pytest.raises(RuntimeError,match="controlled"):Market(path)
    raw=Store.__new__(Store);raw.path=path
    with raw.connect() as c:
        assert c.execute("PRAGMA user_version").fetchone()[0]==4
        assert not c.execute("SELECT 1 FROM sqlite_master WHERE name='should_rollback'").fetchone()
    monkeypatch.setattr(migration5,"upgrade",original)
    check_store(Market(path).store)


def legacy(tmp_path, state="待确认"):
    # Actual v1 DDL and v2-v4 migration functions; synthetic records, no user database.
    path=tmp_path/"synthetic-v4.sqlite"
    store=Store.__new__(Store);store.path=path;store.migration_backup=None
    with store.connect() as c:
        c.executescript(SCHEMA)
        store._upgrade_v2(c,existing=False)
        store._upgrade_v3(c,existing=False)
        store._upgrade_v4(c,existing=False)
    clock=ManualClock();auth=Auth(store,clock)
    seller=auth.register("13800000011","legacy-seller","Review123!","seller")
    buyer=auth.register("13800000012","legacy-buyer","Review123!","buyer")
    with store.transaction() as c:
        pid=c.execute("INSERT INTO products(seller_id,title,category,description,price_cents,state,submitted,created_at) VALUES(?,?,?,?,?,?,1,?)",
            (seller,"legacy book","图书","synthetic item",1000,"已预约" if state=="待确认" else "待交易",clock.now_ms())).lastrowid
        rid=c.execute("INSERT INTO reservations(product_id,buyer_id,state,created_at,deadline,snapshot_price_cents,snapshot_origin) VALUES(?,?,?,?,?,1000,'booking')",
            (pid,buyer,state,clock.now_ms(),clock.now_ms()+DAY_MS)).lastrowid
    m=Market(path,clock);token=m.auth.login("13800000011","Review123!")
    return m,clock,token,pid,rid


@pytest.mark.parametrize("action",["agree","reject","timeout","complete"])
def test_N05_legacy(tmp_path,action):
    m,clock,token,pid,rid=legacy(tmp_path,"待交易" if action=="complete" else "待确认")
    if action=="timeout":
        clock.advance(DAY_MS)
        assert m.bookings.expire_reservation(rid)
    else:m.bookings.act_reservation(token,rid,1,action)
    expected={"agree":("待交易","待交易","面交中"),"reject":("已发布","已拒绝","已拒绝"),
        "timeout":("已发布","超时取消","超时取消"),"complete":("已售出","已完成","已完成")}[action]
    with m.store.connect() as c:
        row=c.execute("SELECT p.state,r.state,d.phase FROM products p JOIN reservations r ON r.product_id=p.id JOIN delivery_orders d ON d.reservation_id=r.id WHERE r.id=?",(rid,)).fetchone()
        assert tuple(row)==expected
    assert m.health_check()=="ok"


@pytest.mark.parametrize("edited,pictured",[(False,False),(True,False),(True,True)])
def test_N06_draft_delete(env,edited,pictured):
    e=env
    item=e.m.products.create_draft(e.t["seller"],photos=[photo()] if pictured else [])
    if edited:item=e.m.products.edit_product(e.t["seller"],item["id"],item["version"],title="edited")
    with e.m.store.connect() as c:
        notices=c.execute("SELECT count(*) FROM business_notices WHERE product_id=?",(item["id"],)).fetchone()[0]
        logs=c.execute("SELECT count(*) FROM audit_logs WHERE product_id=?",(item["id"],)).fetchone()[0]
    assert e.m.products.delete_draft(e.t["seller"],item["id"],item["version"])
    with e.m.store.connect() as c:
        assert not c.execute("SELECT 1 FROM products WHERE id=?",(item["id"],)).fetchone()
        assert c.execute("SELECT count(*) FROM business_notices WHERE product_id IS NULL").fetchone()[0]>=notices
        assert c.execute("SELECT count(*) FROM audit_logs WHERE product_id=?",(item["id"],)).fetchone()[0]>=logs+1
        assert not c.execute("PRAGMA foreign_key_check").fetchall()


@pytest.mark.parametrize("kind",["submitted","outsider"])
def test_N07_forbidden_delete(env,kind):
    e=env
    item=e.m.products.create_draft(e.t["seller"],"book",e.category,"description","10",photos=[photo()])
    if kind=="submitted":item=e.m.products.submit(e.t["seller"],item["id"],item["version"])
    with pytest.raises(BusinessError):
        e.m.products.delete_draft(e.t["outsider"] if kind=="outsider" else e.t["seller"],item["id"],item["version"])
    assert e.m.queries.detail(e.t["seller"],item["id"])


@pytest.mark.parametrize("length",[22,40])
def test_N08_place_region_edit(env,length):
    e=env
    place=e.m.places.save(e.t["seller"],"","public point",city="甲"*length,district="乙"*length)
    item=e.m.products.create_draft(e.t["seller"],meeting_place_id=place,handoff_method="仅面交")
    edited=e.m.products.edit_product(e.t["seller"],item["id"],item["version"],title="changed")
    assert edited["meeting_region"]=="甲"*length+" "+"乙"*length
    with pytest.raises(BusinessError):
        e.m.products.edit_product(e.t["seller"],item["id"],edited["version"],region="甲"*86)

