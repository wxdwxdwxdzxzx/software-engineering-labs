import sys,tempfile,json
from pathlib import Path
sys.path.insert(0,str(Path(sys.argv[1]).resolve()/'src'))
from marketplace.db import Store,SCHEMA
from marketplace.auth import Auth
from marketplace.app import Market
from marketplace.domain import ManualClock,DAY_MS
with tempfile.TemporaryDirectory(prefix='shiguang-legacy-') as td:
 path=Path(td)/'synthetic-v4.sqlite'
 # Synthetic historical fixture: actual v1-v4 DDL, no v4 executable assumed.
 store=Store.__new__(Store);store.path=path;store.migration_backup=None
 with store.connect() as c:
  c.executescript(SCHEMA)
  store._upgrade_v2(c,existing=False)
  store._upgrade_v3(c,existing=False)
  store._upgrade_v4(c,existing=False)
 clock=ManualClock();auth=Auth(store,clock)
 seller_id=auth.register('13800000011','legacy-seller','Review123!','seller-contact')
 buyer_id=auth.register('13800000012','legacy-buyer','Review123!','buyer-contact')
 with store.transaction() as c:
  pid=c.execute("INSERT INTO products(seller_id,title,category,description,price_cents,state,submitted,created_at) VALUES(?,?,?,?,?,'已预约',1,?)",(seller_id,'legacy book','图书','synthetic historical item',1000,clock.now_ms())).lastrowid
  rid=c.execute("INSERT INTO reservations(product_id,buyer_id,state,created_at,deadline,snapshot_price_cents,snapshot_origin) VALUES(?,?,'待确认',?,?,1000,'booking')",(pid,buyer_id,clock.now_ms(),clock.now_ms()+DAY_MS)).lastrowid
  print(json.dumps({'before_upgrade_version':c.execute('PRAGMA user_version').fetchone()[0]}))
 m=Market(path,clock);token=m.auth.login('13800000011','Review123!')
 try:
  result=m.bookings.act_reservation(token,rid,1,'agree')
  print(json.dumps({'result':result},ensure_ascii=False))
 except Exception as e:
  print(json.dumps({'exception':type(e).__name__,'message':str(e)},ensure_ascii=False))
 with m.store.connect() as c:
  print(json.dumps({'after_upgrade_version':c.execute('PRAGMA user_version').fetchone()[0],'product_state':c.execute('SELECT state FROM products WHERE id=?',(pid,)).fetchone()[0],'reservation_state':c.execute('SELECT state FROM reservations WHERE id=?',(rid,)).fetchone()[0],'delivery':dict(c.execute('SELECT mode,phase,legacy FROM delivery_orders WHERE reservation_id=?',(rid,)).fetchone())},ensure_ascii=False))
