import sys, tempfile, json
from pathlib import Path
sys.path.insert(0, str(Path(sys.argv[1]).resolve()/'src'))
from marketplace.app import Market
from marketplace.domain import ManualClock, BusinessError

def emit(case, **data): print(json.dumps({'case':case, **data},ensure_ascii=False))
with tempfile.TemporaryDirectory(prefix='shiguang-review-') as td:
 m=Market(Path(td)/'isolated.sqlite',ManualClock())
 m.auth.provision_admin('review-admin','Review123!')
 admin=m.auth.login('review-admin','Review123!',admin=True)
 uid=m.auth.register('13800000001','review-seller','Review123!','seller-contact')
 m.auth.register('13800000002','review-buyer','Review123!','buyer-contact')
 seller=m.auth.login('13800000001','Review123!'); buyer=m.auth.login('13800000002','Review123!')
 p=m.products.create_draft(seller)
 p=m.products.edit_product(seller,p['id'],p['version'],title='edited draft')
 try:
  m.products.delete_draft(seller,p['id'],p['version'])
  emit('draft_delete',result='deleted')
 except BusinessError as e:
  emit('draft_delete',error=str(e),cause=repr(e.__cause__),still_present=bool(m.queries.detail(seller,p['id'])))
 p=m.products.create_draft(seller,'违规候选商品','图书','复现用商品','10')
 p=m.products.submit(seller,p['id'],p['version'])
 p=m.products.review(admin,p['id'],p['version'],True)
 rid=m.reports.report_product(buyer,p['id'],p['version'],'商品涉嫌禁售','report-offline')
 p=m.products.take_down(seller,p['id'],p['version'])
 result=m.reports.resolve_report(admin,rid,p['version'],True,'核实为禁售商品')
 p=m.queries.detail(seller,p['id'])
 emit('offline_report',report_result=result,state=p['state'],blocked=p['listing_blocked'])
 p=m.products.relist(seller,p['id'],p['version'])
 p=m.products.review(admin,p['id'],p['version'],True)
 emit('offline_report_relist',state=p['state'],blocked=p['listing_blocked'],search_ids=[x['id'] for x in m.queries.search(buyer)['items']])
 value='12.34000000000000000000000000001'
 try:
  p=m.products.create_draft(seller,'精度复现商品','图书','复现用商品',value)
  emit('money_precision',input=value,stored_cents=p['price_cents'])
 except BusinessError as e: emit('money_precision',error=str(e))
 emit('health',result=m.health_check())
