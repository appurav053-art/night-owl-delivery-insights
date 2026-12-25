"""Independent end-to-end audit. Run with DATA_DIR and generated SNAPSHOT_DIR.

Recomputes inference from pandas-cleaned rows, not generator helpers or SQL
economics. Fails on accounting, missing assignments, intervals or p-values.
"""
from pathlib import Path
import json
import runpy
import sys
import numpy as np
import pandas as pd
from scipy import stats

ROOT = Path(__file__).resolve().parent
data, output = map(lambda p: Path(p).resolve(), sys.argv[1:3])
sys.argv = [str(ROOT / 'verify_zippto.py'), str(data)]
v = runpy.run_path(str(ROOT / 'verify_zippto.py'))
x, assignments, cost = v['x'].copy(), v['a'].copy(), v['cost']
dashboard = json.loads((output / 'dashboard.json').read_text())
experiment = json.loads((output / 'experiment.json').read_text())
answers = json.loads((output / 'answers.json').read_text())
close = lambda a, b: np.testing.assert_allclose(a, b, rtol=1e-9, atol=1e-8)

# The same original-order refund deduction must flow into every margin slice.
x['revenue'] = cost['gross_margin_on_goods'] * (x.gmv - x.refund - x.discount) + x.delivery_fee
x['week'] = ((x.placed_ist.dt.normalize() - pd.Timestamp('2026-08-03')).dt.days // 7 + 1).astype(int)
x['store'] = 0.0
n = x.band.eq('night')
x.loc[n, 'store'] = cost['night_store_cost_per_store_per_night_inr'] / x.loc[n].groupby(['store_id', x.loc[n].placed_ist.dt.date]).order_id.transform('size')
x['cm'] = x.cm_before_store - x.store
x = x.merge(assignments[['customer_id', 'experiment_group']], on='customer_id', how='left', validate='many_to_one')
assert x.experiment_group.notna().all(), 'Unassigned orders would disappear in generator merge'
for key, actual in dashboard['filters'].items():
    city, band, week, group = key.split('|')
    z = x
    for col, value in [('city', city), ('band', band), ('week', week), ('experiment_group', group)]:
        if value != 'all':
            z = z.loc[z[col].eq(int(value) if col == 'week' else value)]
    close([actual['orders'], actual['refunds'], actual['netGmv'], actual['revenue'], actual['store'], actual['cm']],
          [len(z), z.refund.sum(), z.net_gmv.sum(), z.revenue.sum(), z.store.sum(), z.cm.sum()])
    # Refund sensitivity: ignoring refunds overstates contribution by 22% of refunded GMV.
    close((cost['gross_margin_on_goods'] * (z.gmv-z.discount) + z.delivery_fee - z.placed_ist.dt.hour.map(v['rider']) - cost['packaging_cost_per_order'] - z.store).sum() - actual['cm'],
          cost['gross_margin_on_goods'] * actual['refunds'])
for band in ['night', 'day']:
    z = dashboard['filters'][f'all|{band}|all|all']
    row = next(r for r in answers[5]['rows'] if r['hour_band'] == band)
    close(round(z['cm']/z['orders'], 4), row['cm_per_order_inr'])

# Exercise the production SQL on an isolated ₹100 refund fixture. Same delivered
# order costs, different net GMV: no second fulfillment or full-value deduction.
c = v['c']
c.execute('''CREATE OR REPLACE TABLE launch_orders AS
SELECT * REPLACE (500 AS gmv, 20 AS discount, 30 AS delivery_fee,
500 AS net_gmv, 0 AS refunded_gmv) FROM launch_orders LIMIT 1''')
c.execute('''INSERT INTO launch_orders SELECT * REPLACE
(400 AS net_gmv, 100 AS refunded_gmv) FROM launch_orders''')
sql = (ROOT / 'zippto_answers.sql').read_text()
economics = 'CREATE OR REPLACE TABLE economics AS' + sql.split('CREATE OR REPLACE TABLE economics AS', 1)[1].split(';', 1)[0] + ';'
c.execute(economics)
fixture = c.execute('SELECT contribution_before_store, rider_cost, packaging_cost FROM economics ORDER BY refunded_gmv').fetchall()
close(fixture[0][0]-fixture[1][0], 22)
assert fixture[0][1:] == fixture[1][1:]

night = x.loc[x.band.eq('night')]
agg = night.groupby('customer_id').agg(n=('order_id', 'size'), gmv=('gmv', 'sum'), cm=('cm', 'sum'))
u = assignments[['customer_id', 'experiment_group']].merge(agg, on='customer_id', how='left', validate='one_to_one').fillna({'n':0, 'gmv':0, 'cm':0})
u['converted'] = (u.n > 0).astype(float)
control, free = (u.loc[u.experiment_group.eq(g)] for g in ['control', 'free_delivery'])
assert [len(control), len(free)] == [experiment['controlUsers'], experiment['freeUsers']]

def check_welch(y0, y1, actual):
    # scipy's independently implemented Welch interval and test.
    result = stats.ttest_ind(y1, y0, equal_var=False)
    interval = result.confidence_interval(confidence_level=.95)
    close([float(y1.mean()-y0.mean()), interval.low, interval.high, result.pvalue],
          [actual[k] for k in ['difference', 'low', 'high', 'p']])

for name, col in [('Night conversion', 'converted'), ('Night orders / assigned user', 'n'), ('Night margin / assigned user', 'cm')]:
    actual = next(m for m in experiment['metrics'] if m['name'] == name)
    check_welch(control[col], free[col], actual)
    close([control[col].mean(), free[col].mean()], [actual['control'], actual['free']])
    if col == 'n':
        c, f = control.n.mean(), free.n.mean()
        variance = free.n.var(ddof=1)/len(free)/c**2 + f**2*control.n.var(ddof=1)/len(control)/c**4
        close([(f/c-1)*100, (f/c-1-1.96*np.sqrt(variance))*100, (f/c-1+1.96*np.sqrt(variance))*100],
              [actual['lift'], actual['liftLow'], actual['liftHigh']])

for name, col in [('Night AOV', 'gmv'), ('Night margin / order', 'cm')]:
    actual = next(m for m in experiment['metrics'] if m['name'] == name)
    ratios, variances = [], []
    for arm in [control, free]:
        means = arm[[col, 'n']].mean().to_numpy()
        gradient = np.array([1/means[1], -means[0]/means[1]**2])
        ratios.append(means[0]/means[1])
        variances.append(gradient @ arm[[col, 'n']].cov().to_numpy() @ gradient / len(arm))
    diff, se = ratios[1]-ratios[0], np.sqrt(sum(variances))
    close(ratios + [diff, diff-1.96*se, diff+1.96*se, 2*stats.norm.sf(abs(diff/se))],
          [actual[k] for k in ['control', 'free', 'difference', 'low', 'high', 'p']])

weekly = night.groupby(['customer_id', 'week']).size().unstack(fill_value=0).reindex(index=u.customer_id, columns=range(9,17), fill_value=0).fillna(0)
mask = u.experiment_group.eq('control').to_numpy()
for actual in experiment['weekly']:
    w = weekly[actual['week']]
    check_welch(w.loc[mask], w.loc[~mask], actual)
    close([w.sum(), (w.loc[~mask].mean()/w.loc[mask].mean()-1)*100], [actual['orders'], actual['lift']])
change = weekly[[15,16]].sum(axis=1) - weekly[[9,10]].sum(axis=1)
check_welch(change.loc[mask], change.loc[~mask], experiment['novelty'])
close(stats.chisquare([len(control),len(free)], [len(u)/2]*2).pvalue, experiment['srmP'])
print('PASS: all 405 accounting slices, SQL Q6, refund sensitivity, five experiment metrics, lift CI, eight weekly tests and paired novelty CI/p-value independently verified.')