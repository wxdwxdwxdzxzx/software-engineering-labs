from pathlib import Path
import json, shutil
root=Path(__file__).resolve().parent
src=root/'project/src/marketplace'
p=src/'db.py';s=p.read_text(encoding='utf8')
s=s.replace('        with self.connect() as conn:\n            conn.execute("PRAGMA journal_mode=WAL")','        from .startup_lock import initialization_lock\n\n        with initialization_lock(self.path), self.connect() as conn:\n            conn.execute("PRAGMA journal_mode=WAL")',1)
p.write_text(s,encoding='utf8',newline='\n')
p=src/'bookings.py';s=p.read_text(encoding='utf8')
needle='            self.change(conn, user["id"], label, item, new_p, now, current, new_r)'
s=s.replace(needle,'''            if action == "agree":
                conn.execute(
                    "UPDATE delivery_orders SET phase='面交中' WHERE reservation_id=? AND legacy=1",
                    (reservation_id,),
                )
'''+needle);p.write_text(s,encoding='utf8',newline='\n')
p=src/'products.py';s=p.read_text(encoding='utf8').replace('            conn.execute("DELETE FROM products WHERE id=?", (product_id,))','''            conn.execute("UPDATE business_notices SET product_id=NULL WHERE product_id=?", (product_id,))
            conn.execute("DELETE FROM products WHERE id=?", (product_id,))''').replace('clean_text(region, "所在区域", 40, 0)','clean_text(region, "所在区域", 85, 0)')
p.write_text(s,encoding='utf8',newline='\n')
archive=root/'test/history/pre_revision_20261208'
for rel in ['results','coverage']:
 shutil.copytree(root/'test'/rel,archive/rel,dirs_exist_ok=True)
p=root/'analyze/Pylint/false_positive.json';data=json.loads(p.read_text(encoding='utf8'))
v=data['P-FP-01'];v['reason']=v['why_false_positive']='真实继承链为 Desktop(FeatureViews) → FeatureViews(DeliveryViews)。Desktop.__init__ 在调用视图方法前初始化 root，独立混入类推断缺少该上下文。'
v['evidence']=['fixtures/baseline/src/marketplace/ui.py: Desktop.__init__','fixtures/baseline/src/marketplace/ui_features.py: FeatureViews(DeliveryViews)','raw/baseline.json: ui_delivery.py:24 E1101']
p.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
p=root/'analyze/ESBMC/replay_counterexamples.py';s=p.read_text(encoding='utf8').replace('injected_freight.stdout.txt','injected_freight.stderr.txt').replace('injected_expiry.stdout.txt','injected_expiry.stderr.txt');p.write_text(s,encoding='utf8')
p=root/'test/fuzz/run_experiment.py';s=p.read_text(encoding='utf8').replace('    OUT.mkdir(parents=True, exist_ok=True)','    OUT.mkdir(parents=True, exist_ok=False)');p.write_text(s,encoding='utf8')
print('Applied four business fixes and record corrections')
