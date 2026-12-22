"""Independent pandas checks against DuckDB. Requires pandas and duckdb.
Run: python verify_zippto.py /path/to/extracted/dataset
Keep zippto_answers.sql beside this file.
"""
from pathlib import Path
import os, sys
import numpy as np
import pandas as pd
import duckdb

data = Path(sys.argv[1]).resolve()
sql = (Path(__file__).parent / 'zippto_answers.sql').read_text().split('-- ANSWER QUERIES')[0]
os.chdir(data)
c = duckdb.connect()
c.execute(sql)
r = pd.read_csv('orders.csv')
legacy = r.source_system.eq('legacy_pos')
t = pd.Series(pd.NaT, index=r.index, dtype='datetime64[ns]')
t.loc[legacy] = pd.to_datetime(r.loc[legacy,'created_at'], utc=True).dt.tz_convert('Asia/Kolkata').dt.tz_localize(None)
t.loc[~legacy] = pd.to_datetime(r.loc[~legacy,'created_at'])
r['placed_ist'] = t
aliases = {'bengaluru':'Bengaluru','bangalore':'Bengaluru','blr':'Bengaluru','mumbai':'Mumbai','bombay':'Mumbai','gurugram':'Gurugram','gurgaon':'Gurugram','hyderabad':'Hyderabad','hyd':'Hyderabad'}
r['city'] = r.city.str.strip().str.lower().map(aliases)
cols = [x for x in r.columns if x not in ['source_system','created_at']]
assert not r[cols].drop_duplicates().order_id.duplicated().any(), 'Conflicting normalized duplicates'
u = r.drop_duplicates('order_id')
d = u.loc[~u.is_test & u.status.eq('DELIVERED')].copy()
ref = u.loc[~u.is_test & u.status.eq('REFUNDED')].copy()
ref['original'] = ref.order_id.str.replace(r'-R$', '', regex=True)
refunds = -ref.groupby('original').gmv.sum()
x = d.loc[d.placed_ist >= pd.Timestamp('2026-09-28')].copy()
x['refund'] = x.order_id.map(refunds).fillna(0)
x['net_gmv'] = x.gmv-x.refund
x['band'] = np.where(x.placed_ist.dt.hour < 4, 'night','day')
s = pd.read_csv('stores.csv')
import json
cost = json.loads(Path('cost_sheet.json').read_text())
rider = pd.read_csv('cost_rider_by_hour.csv').set_index('hour').rider_cost_per_order
x['cm_before_store'] = cost['gross_margin_on_goods']*(x.net_gmv-x.discount)+x.delivery_fee-x.placed_ist.dt.hour.map(rider)-cost['packaging_cost_per_order']
num_nights = (d.placed_ist.max().normalize()-pd.Timestamp('2026-09-28')).days+1
store_costs = s.loc[s.night_enabled].groupby('city').size()*num_nights*cost['night_store_cost_per_store_per_night_inr']
scalar = lambda q: c.execute(q).fetchone()[0]
close = lambda a,b: np.testing.assert_allclose(float(a),float(b),rtol=1e-10,atol=1e-7)
assert len(d)==scalar('SELECT count(*) FROM delivered')
assert len(r)-len(u)==scalar('SELECT count(*) FROM raw_orders')-scalar('SELECT count(*) FROM deduplicated')
assert int(legacy.sum())==scalar("SELECT count(*) FROM raw_orders WHERE ends_with(created_at,'Z')")
assert len(x)==scalar('SELECT count(*) FROM launch_orders')
assert num_nights==56
for city,gmv in x.groupby('city').net_gmv.sum().items():
 close(gmv,c.execute('SELECT sum(net_gmv) FROM launch_orders WHERE city=?',[city]).fetchone()[0])
for band,g in x.groupby('band'):
 close(len(g)/len(x),c.execute('SELECT count(*)*1.0/(SELECT count(*) FROM launch_orders) FROM launch_orders WHERE hour_band=?',[band]).fetchone()[0])
 close(g.gmv.mean(),c.execute('SELECT avg(gmv) FROM launch_orders WHERE hour_band=?',[band]).fetchone()[0])
 close((g.delivered_minutes<=g.promised_minutes).mean(),c.execute('SELECT avg((delivered_minutes<=promised_minutes)::INTEGER) FROM launch_orders WHERE hour_band=?',[band]).fetchone()[0])
 close(g.refund.sum()/g.gmv.sum(),c.execute('SELECT sum(refunded_gmv)/sum(gmv) FROM launch_orders WHERE hour_band=?',[band]).fetchone()[0])
 cm=(g.cm_before_store.sum()-(store_costs.sum() if band=='night' else 0))/len(g)
 close(cm,c.execute('SELECT cm_per_order FROM contribution_by_band WHERE hour_band=?',[band]).fetchone()[0])
night=x.loc[x.band.eq('night')]
for city,g in night.groupby('city'):
 close((g.cm_before_store.sum()-store_costs[city])/len(g),c.execute('SELECT night_cm_per_order FROM contribution_by_city WHERE city=?',[city]).fetchone()[0])
repeat=night.groupby('customer_id').size()
close((repeat>=2).mean(),scalar("WITH n AS (SELECT count(*) n FROM launch_orders WHERE hour_band='night' GROUP BY customer_id) SELECT avg((n>=2)::INTEGER) FROM n"))
a=pd.read_csv('experiment_assignment.csv')
a['night_orders']=a.customer_id.map(repeat).fillna(0)
f=a.groupby('experiment_group').night_orders.mean()
for group,mean in f.items():
 close(mean,c.execute('SELECT orders_per_assigned_user FROM experiment_frequency WHERE experiment_group=?',[group]).fetchone()[0])
close(f.free_delivery/f.control-1,scalar("SELECT (SELECT orders_per_assigned_user FROM experiment_frequency WHERE experiment_group='free_delivery')/(SELECT orders_per_assigned_user FROM experiment_frequency WHERE experiment_group='control')-1"))
# User-defined boundary rules, not formatting or snapshot checks.
assert [v.hour<4 for v in pd.to_datetime(['2026-09-28 00:00:00','2026-09-28 03:59:59','2026-09-28 04:00:00'])]==[True,True,False]
assert pd.Timestamp('2026-09-27 18:30:00Z').tz_convert('Asia/Kolkata')==pd.Timestamp('2026-09-28 00:00:00',tz='Asia/Kolkata')
assert pd.Timestamp('2026-09-27 23:59:59')<pd.Timestamp('2026-09-28 00:00:00')
assert ref.original.isin(d.order_id).all()
assert night.store_id.isin(s.loc[s.night_enabled,'store_id']).all()
assert len(a)==a.customer_id.nunique()
print('PASS: all 12 answers cross-checked independently with pandas; timezone, launch, duplicate, refund, assignment and cost-calendar checks passed.')
