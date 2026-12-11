import sys,tempfile,json
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from marketplace.app import Market
from marketplace.domain import ManualClock,BusinessError,DAY_MS

def refused(fn):
 try:fn()
 except BusinessError:return True
 return False
with tempfile.TemporaryDirectory(prefix='shiguang-guards-') as td:
 m=Market(Path(td)/'isolated.sqlite',ManualClock())
 m.auth.provision_admin('guard-admin','Review123!');a=m.auth.login('guard-admin','Review123!',admin=True)
 sid=m.auth.register('13800000021','guard-seller','Review123!','seller-contact')
 bid=m.auth.register('13800000022','guard-buyer','Review123!','buyer-contact')
 m.auth.register('13800000023','guard-other','Review123!','other-contact')
 s=m.auth.login('13800000021','Review123!');b=m.auth.login('13800000022','Review123!');o=m.auth.login('13800000023','Review123!')
 p=m.products.create_draft(s,'面交商品','图书','guard item','10');p=m.products.submit(s,p['id'],p['version']);p=m.products.review(a,p['id'],p['version'],True)
 assert refused(lambda:m.bookings.reserve(s,p['id'],p['version'],'self'))
 r=m.bookings.reserve(b,p['id'],p['version'],'face')
 dup=m.bookings.reserve(b,p['id'],p['version'],'face');assert dup['id']==r['id'] and dup['duplicate']
 assert refused(lambda:m.reviews.submit(b,r['id'],5,'not complete yet'))
 p=m.queries.detail(s,p['id']);r=m.bookings.act_reservation(s,r['id'],p['version'],'agree')
 assert refused(lambda:m.bookings.act_reservation(s,r['id'],m.queries.detail(s,p['id'])['version'],'complete'))
 assert refused(lambda:m.bookings.handoff(o,r['id']))
 p=m.queries.detail(s,p['id']);r=m.delivery.confirm(s,r['id'],p['version'],'request_handoff')
 p=m.queries.detail(b,p['id']);r=m.delivery.confirm(b,r['id'],p['version'],'confirm_handoff');assert r['state']=='已完成'
 assert m.reviews.submit(b,r['id'],5,'completed trade')>0
 # A due reservation is legitimately cleaned up even if the stale write fails.
 p=m.products.create_draft(s,'超时商品','图书','guard item','10');p=m.products.submit(s,p['id'],p['version']);p=m.products.review(a,p['id'],p['version'],True)
 r=m.bookings.reserve(b,p['id'],p['version'],'timeout');v=m.queries.detail(s,p['id'])['version']
 m.clock.advance(DAY_MS)
 assert refused(lambda:m.bookings.act_reservation(s,r['id'],v,'agree'))
 assert m.queries.detail(s,p['id'])['state']=='已发布'
 with m.store.connect() as c:assert c.execute('SELECT state FROM reservations WHERE id=?',(r['id'],)).fetchone()[0]=='超时取消'
 assert m.health_check()=='ok'
 print(json.dumps({'checks':['self_booking_refused','reservation_retry_same_id','review_before_complete_refused','new_face_seller_complete_refused','unrelated_contacts_refused','two_party_face_completion','review_after_complete_allowed','expiry_preserved_after_refusal'],'result':'ok'},ensure_ascii=False))
