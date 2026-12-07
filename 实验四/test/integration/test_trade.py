"""Real seven-module collaboration plus state, privacy and transaction regressions."""

import threading
from concurrent.futures import ThreadPoolExecutor
from io import BytesIO

import pytest
from marketplace.domain import DAY_MS, BusinessError
from PIL import Image


def photo():
    stream = BytesIO()
    Image.new("RGB", (32, 24), "white").save(stream, "PNG")
    return stream.getvalue()


def version(e, pid):
    return e.m.queries.detail(e.t["seller"], pid)["version"]


def publish(e, *, title="正常邮寄商品", mode="仅邮寄", free_shipping=False, shipping_fee="6.80"):
    item = e.m.products.create_draft(
        e.t["seller"],
        title,
        e.category,
        "真实服务测试：包含配件，无私人数据",
        "88.20",
        photos=[photo()],
        handoff_method=mode,
        free_shipping=free_shipping,
        shipping_fee=shipping_fee,
        origin_city="北京市",
        origin_district="海淀区",
    )
    pid = item["id"]
    e.m.products.submit(e.t["seller"], pid, item["version"])
    e.m.products.review(e.t["admin"], pid, version(e, pid), True, "资料完整")
    return pid


def address(e, who, kind="收货"):
    return e.m.addresses.save(
        e.t[who],
        kind=kind,
        recipient="测试收发件人",
        telephone="010-88886666",
        province="上海市",
        city="上海市",
        district="徐汇区",
        detail="公开服务点100号（测试）",
        is_default=True,
    )


def reserve(e, pid, key="reserve-one", mode="邮寄"):
    aid = address(e, "buyer") if mode == "邮寄" else None
    return e.m.bookings.reserve(
        e.t["buyer"], pid, version(e, pid), key, delivery_mode=mode, address_id=aid
    )


def agree(e, rid, pid):
    return e.m.bookings.act_reservation(e.t["seller"], rid, version(e, pid), "agree")


def assert_states(e, pid, rid, pstate, rstate, phase):
    row = e.m.queries.detail(e.t["buyer"], pid)
    delivery = e.m.delivery.detail(e.t["buyer"], rid)
    assert (row["state"], delivery["reservation"]["state"], delivery["phase"]) == (
        pstate,
        rstate,
        phase,
    )
    assert e.m.health_check() == "ok"
    return delivery


def facts(e):
    with e.m.store.connect() as conn:
        return {
            table: conn.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
            for table in (
                "reservations",
                "delivery_requests",
                "shipment_events",
                "audit_logs",
                "business_notices",
            )
        }


def test_I01_seven_module_postal_trade(env):
    e = env
    pid = publish(e)
    assert (
        e.m.queries.search(e.t["buyer"], keyword="正常 邮寄", region="北京市 海淀区")["total"] == 1
    )
    search = e.m.queries.search(e.t["buyer"])["items"][0]
    assert not {"review_reason", "reviewer_id", "meeting_point", "phone"} & search.keys()
    assert search["cover_thumbnail"]
    booking = reserve(e, pid)
    rid = booking["id"]
    detail = assert_states(e, pid, rid, "已预约", "待确认", "待卖家确认")
    assert (
        detail["goods_cents"] == 8820
        and detail["freight_cents"] == 680
        and detail["total_cents"] == 9500
    )
    assert e.m.delivery.detail(e.t["seller"], rid)["receiver"] is None
    agree(e, rid, pid)
    assert_states(e, pid, rid, "待交易", "待交易", "待发货")
    cid = e.m.messaging.open_for_order(e.t["buyer"], rid)["id"]
    mid = e.m.messaging.send(e.t["buyer"], cid, "请按约定寄送", "message-one")
    assert e.m.messaging.messages(e.t["seller"], cid)[0]["id"] == mid
    assert len(e.m.messaging.notices(e.t["seller"])) >= 2
    sender = address(e, "seller", "发货")
    e.m.delivery.ship(
        e.t["seller"], rid, version(e, pid), "演示快递", "LAB400001", sender, request_key="ship-one"
    )
    detail = assert_states(e, pid, rid, "待交易", "待交易", "已发货")
    assert detail["shipments"][0]["tracking_number"] == "LAB400001"
    assert detail["receiver"]["district"] == "徐汇区"
    e.m.delivery.confirm(
        e.t["buyer"], rid, version(e, pid), "confirm_receipt", request_key="receive-one"
    )
    assert_states(e, pid, rid, "已售出", "已完成", "已完成")
    review_id = e.m.reviews.submit(e.t["buyer"], rid, 5, "实物与描述一致")
    public = e.m.reviews.public(e.t["outsider"], e.ids["seller"])
    assert public["count"] == 1 and public["average"] == 5 and public["items"][0]["id"] == review_id
    assert e.m.reviews.submit(e.t["buyer"], rid, 5, "实物与描述一致") == review_id
    with e.m.store.connect() as conn:
        assert (
            conn.execute("SELECT COUNT(*) FROM reservations WHERE product_id=?", (pid,)).fetchone()[
                0
            ]
            == 1
        )
        assert (
            conn.execute(
                "SELECT COUNT(*) FROM reservation_photos WHERE reservation_id=?", (rid,)
            ).fetchone()[0]
            == 1
        )
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    e.m.addresses.delete(e.t["buyer"], e.m.addresses.list(e.t["buyer"])[0]["id"])
    assert e.m.delivery.detail(e.t["buyer"], rid)["receiver"]["detail"].startswith("公开服务点")


def test_I02_permissions_idempotency_stale_and_cancellation(env):
    e = env
    pid = publish(e)
    old_v = version(e, pid)
    b = reserve(e, pid)
    rid = b["id"]
    aid = e.m.addresses.list(e.t["buyer"])[0]["id"]
    count = facts(e)
    duplicate = e.m.bookings.reserve(
        e.t["buyer"], pid, old_v, "reserve-one", delivery_mode="邮寄", address_id=aid
    )
    assert duplicate["id"] == rid and duplicate["duplicate"] and facts(e) == count
    with pytest.raises(BusinessError):
        e.m.bookings.reserve(e.t["buyer"], pid, old_v, "reserve-one", delivery_mode="面交")
    with pytest.raises(BusinessError):
        e.m.delivery.detail(e.t["outsider"], rid)
    with pytest.raises(BusinessError):
        e.m.reviews.submit(e.t["buyer"], rid, 5, "尚未完成不能评价")
    with pytest.raises(BusinessError):
        e.m.bookings.act_reservation(e.t["seller"], rid, old_v, "agree")
    assert facts(e) == count
    agree(e, rid, pid)
    sender = address(e, "seller", "发货")
    before = facts(e)
    with pytest.raises(BusinessError):
        e.m.delivery.ship(e.t["buyer"], rid, version(e, pid), "演示", "LAB400002", sender)
    with pytest.raises(BusinessError):
        e.m.delivery.confirm(e.t["buyer"], rid, version(e, pid), "confirm_receipt")
    assert facts(e) == before
    v = version(e, pid)
    e.m.delivery.ship(e.t["seller"], rid, v, "演示", "LAB400002", sender, request_key="s2")
    count = facts(e)
    e.m.delivery.ship(e.t["seller"], rid, v, "演示", "LAB400002", sender, request_key="s2")
    assert facts(e) == count
    for who, action in [("seller", "complete"), ("buyer", "cancel_trade")]:
        with pytest.raises(BusinessError):
            e.m.bookings.act_reservation(e.t[who], rid, version(e, pid), action)
    with pytest.raises(BusinessError):
        e.m.delivery.confirm(e.t["seller"], rid, version(e, pid), "confirm_receipt")
    assert_states(e, pid, rid, "待交易", "待交易", "已发货")


def test_I03_timeout_boundary_keeps_legitimate_cleanup(env):
    e = env
    pid = publish(e)
    rid = reserve(e, pid)["id"]
    e.clock.advance(DAY_MS - 1)
    assert not e.m.bookings.expire_reservation(rid)
    e.clock.advance(1)
    v = version(e, pid)  # detail sweeps exactly-due expiry before returning.
    with pytest.raises(BusinessError):
        e.m.bookings.act_reservation(e.t["seller"], rid, v, "agree")
    assert_states(e, pid, rid, "已发布", "超时取消", "超时取消")
    replacement = e.m.bookings.reserve(
        e.t["buyer"],
        pid,
        version(e, pid),
        "new-after-timeout",
        delivery_mode="邮寄",
        address_id=e.m.addresses.list(e.t["buyer"])[0]["id"],
    )
    assert not e.m.bookings.expire_reservation(rid)
    assert_states(e, pid, replacement["id"], "已预约", "待确认", "待卖家确认")


def test_I04_failed_business_after_due_cleanup(env):
    e = env
    pid = publish(e)
    rid = reserve(e, pid)["id"]
    old_v = version(e, pid)
    e.clock.advance(DAY_MS)
    with pytest.raises(BusinessError):
        e.m.bookings.act_reservation(e.t["seller"], rid, old_v, "agree")
    assert_states(e, pid, rid, "已发布", "超时取消", "超时取消")
    logs = e.m.queries.logs(e.t["admin"], str(pid))
    assert any(x["actor"] == "SYSTEM" and x["action"] == "预约超时取消" for x in logs)
    assert not any(x["action"] == "卖家同意预约" for x in logs)


def test_I05_freight_snapshot_matches_listing(env):
    e = env
    pid = publish(e)
    rid = reserve(e, pid)["id"]
    detail = e.m.delivery.detail(e.t["buyer"], rid)
    assert detail["goods_cents"] == 8820
    assert detail["freight_cents"] == 680
    assert detail["total_cents"] == 9500
    assert e.m.health_check() == "ok"


def test_I06_expiry_at_exact_deadline(env):
    e = env
    pid = publish(e)
    rid = reserve(e, pid)["id"]
    e.clock.advance(DAY_MS - 1)
    assert not e.m.bookings.expire_reservation(rid)
    e.clock.advance(1)
    assert e.m.bookings.expire_reservation(rid)
    assert_states(e, pid, rid, "已发布", "超时取消", "超时取消")


def test_I07_audit_failure_rolls_back_shipping(env):
    e = env
    pid = publish(e)
    rid = reserve(e, pid)["id"]
    agree(e, rid, pid)
    sender = address(e, "seller", "发货")
    before = facts(e)
    with e.m.store.transaction() as conn:
        conn.execute(
            "CREATE TRIGGER lab_fail_audit BEFORE INSERT ON audit_logs WHEN NEW.action='卖家录入运单并发货' BEGIN SELECT RAISE(ABORT,'lab injected audit failure'); END"
        )
    with pytest.raises(BusinessError, match="数据库操作失败"):
        e.m.delivery.ship(e.t["seller"], rid, version(e, pid), "演示", "LAB400007", sender)
    assert facts(e) == before
    assert_states(e, pid, rid, "待交易", "待交易", "待发货")


def test_I08_same_account_buys_sells_and_concurrent_unique(env):
    e = env
    pid = publish(e)
    own = e.m.products.create_draft(e.t["buyer"], "买家也出售商品", e.category, "同时买卖", "9.99")
    assert own["seller_id"] == e.ids["buyer"]
    aid = address(e, "buyer")
    outsider_aid = address(e, "outsider")
    v = version(e, pid)
    barrier = threading.Barrier(2)

    def attempt(who, addr):
        barrier.wait()
        try:
            return e.m.bookings.reserve(
                e.t[who], pid, v, "race-" + who, delivery_mode="邮寄", address_id=addr
            )
        except BusinessError as exc:
            return str(exc)

    with ThreadPoolExecutor(max_workers=2) as pool:
        f1 = pool.submit(attempt, "buyer", aid)
        f2 = pool.submit(attempt, "outsider", outsider_aid)
        results = [f1.result(), f2.result()]
    assert sum(isinstance(x, dict) for x in results) == 1
    assert "手慢了，商品已被他人预约" in results
    assert e.m.health_check() == "ok"


def test_I09_issue_reject_withdraw_and_region_regression(env):
    e = env
    pid = publish(e)
    for region in ("北京市", "北京市 海淀区", "海淀区", " 北京 "):
        assert e.m.queries.search(e.t["buyer"], region=region)["total"] == 1
    assert e.m.queries.search(e.t["buyer"], region="%")["total"] == 0
    rid = reserve(e, pid)["id"]
    agree(e, rid, pid)
    sender = address(e, "seller", "发货")
    e.m.delivery.ship(e.t["seller"], rid, version(e, pid), "演示", "LAB400009", sender)
    issue = e.m.delivery.open_issue(e.t["buyer"], rid, version(e, pid), "未收到商品", "测试协商")
    iid = issue["issue_id"]
    e.m.delivery.resolve_issue(e.t["seller"], rid, version(e, pid), iid, "继续履约")
    e.m.delivery.resolve_issue(e.t["buyer"], rid, version(e, pid), iid, "拒绝方案")
    detail = e.m.delivery.detail(e.t["buyer"], rid)
    assert detail["issues"][0]["state"] == "协商中" and not detail["issues"][0]["proposal"]
    e.m.delivery.resolve_issue(e.t["seller"], rid, version(e, pid), iid, "继续履约")
    e.m.delivery.resolve_issue(e.t["buyer"], rid, version(e, pid), iid, "撤回异常")
    assert_states(e, pid, rid, "待交易", "待交易", "已发货")
    assert e.m.delivery.detail(e.t["buyer"], rid)["issues"][0]["state"] == "已撤回"
