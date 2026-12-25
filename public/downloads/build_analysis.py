"""Rebuild anonymized dashboard snapshots and experiment readout.
Usage: python analysis/build_analysis.py EXTRACTED_DATA OUTPUT_DIR
Requirements: duckdb pandas numpy scipy
No raw identifiers are written to OUTPUT_DIR.
"""
from pathlib import Path
import os, sys, json
import duckdb
import numpy as np
import pandas as pd
from scipy import stats

ROOT=Path(__file__).resolve().parent
DATA=Path(sys.argv[1]).resolve(); OUT=Path(sys.argv[2]).resolve(); OUT.mkdir(parents=True,exist_ok=True)
os.chdir(DATA)
c=duckdb.connect()
c.execute((ROOT/'zippto_answers.sql').read_text().split('-- ANSWER QUERIES')[0])
o=c.execute('SELECT * FROM economics').fetchdf()
a=pd.read_csv('experiment_assignment.csv')
customers=pd.read_csv('customers.csv')
s=pd.read_csv('stores.csv')
o=o.merge(a,on='customer_id',validate='many_to_one')
o['week']=((o.placed_ist.dt.normalize()-pd.Timestamp('2026-08-03')).dt.days//7+1).astype(int)
o['date']=o.placed_ist.dt.date
night=o.hour_band.eq('night')
counts=o.loc[night].groupby(['store_id','date']).order_id.transform('count')
o['store_cost']=0.0
night_store_rate=float(c.execute('SELECT night_store_cost_per_store_per_night_inr FROM costs').fetchone()[0])
o.loc[night,'store_cost']=night_store_rate/counts
o['contribution']=o.contribution_before_store-o.store_cost
# No empty store-nights in supplied input. Refuse to silently omit their costs on a new dataset.
assert c.execute('SELECT count(*) FROM store_nights WHERE night_orders=0').fetchone()[0]==0, 'Add a separate empty-store-night ledger for a revised dataset'
assert abs(o.store_cost.sum()-2060800)<1e-6

cities=['Bengaluru','Mumbai','Gurugram','Hyderabad']
filters={}
def summary(x):
 n=len(x); nights=x.loc[x.hour_band.eq('night')].groupby('customer_id').size()
 return {'orders':n,'gmv':float(x.gmv.sum()),'netGmv':float(x.net_gmv.sum()),'refunds':float(x.refunded_gmv.sum()),'discount':float(x.discount.sum()),'revenue':float(x.net_revenue.sum()),'rider':float(x.rider_cost.sum()),'packaging':float(x.packaging_cost.sum()),'store':float(x.store_cost.sum()),'cm':float(x.contribution.sum()),'onTime':int((x.delivered_minutes<=x.promised_minutes).sum()),'nightOrders':int(x.hour_band.eq('night').sum()),'nightCustomers':len(nights),'nightRepeat':int((nights>=2).sum())}
for city in ['all']+cities:
 for band in ['all','night','day']:
  for week in ['all']+[str(i) for i in range(9,17)]:
   for group in ['all','free_delivery','control']:
    x=o
    if city!='all': x=x.loc[x.city.eq(city)]
    if band!='all': x=x.loc[x.hour_band.eq(band)]
    if week!='all': x=x.loc[x.week.eq(int(week))]
    if group!='all': x=x.loc[x.experiment_group.eq(group)]
    filters['|'.join([city,band,week,group])]=summary(x)
store_cells=[]
for (city,band,week,group,store),x in o.groupby(['city','hour_band','week','experiment_group','store_id']):
 store_cells.append({'city':city,'band':band,'week':str(week),'group':group,'storeId':store,'orders':len(x),'gmv':float(x.gmv.sum()),'cm':float(x.contribution.sum())})

# User-level intent-to-treat experiment: all 42,000 assignments, zeros included.
u=a.merge(customers[['customer_id','city','signup_date']],on='customer_id',validate='one_to_one')
ng=o.loc[night].groupby('customer_id').agg(n=('order_id','size'),gmv=('gmv','sum'),cm=('contribution','sum'))
u=u.merge(ng,on='customer_id',how='left').fillna({'n':0,'gmv':0,'cm':0})
u['converted']=(u.n>0).astype(float)
def welch(y0,y1):
 diff=float(np.mean(y1)-np.mean(y0)); se=float(np.sqrt(np.var(y0,ddof=1)/len(y0)+np.var(y1,ddof=1)/len(y1)))
 v0=np.var(y0,ddof=1)/len(y0); v1=np.var(y1,ddof=1)/len(y1)
 df=(v0+v1)**2/(v0*v0/(len(y0)-1)+v1*v1/(len(y1)-1)) if se else 1
 t=stats.t.ppf(.975,df)
 return {'difference':diff,'low':float(diff-t*se),'high':float(diff+t*se),'p':float(stats.ttest_ind(y1,y0,equal_var=False).pvalue)}
def ratio_metric(g,col):
 ratio=float(g[col].sum()/g.n.sum()); influence=(g[col]-ratio*g.n)/g.n.mean()
 return ratio,float(influence.var(ddof=1)/len(g))
ctrl=u.loc[u.experiment_group.eq('control')]; free=u.loc[u.experiment_group.eq('free_delivery')]
metrics=[]
for name,col in [('Night conversion','converted'),('Night orders / assigned user','n'),('Night margin / assigned user','cm')]:
 result=welch(ctrl[col].to_numpy(),free[col].to_numpy())
 m0=float(ctrl[col].mean());m1=float(free[col].mean())
 result.update({'name':name,'control':m0,'free':m1,'lift':(m1/m0-1)*100 if m0 else None})
 if col=='n':
  ratio=m1/m0; se=ratio*np.sqrt(free[col].var(ddof=1)/len(free)/m1**2+ctrl[col].var(ddof=1)/len(ctrl)/m0**2)
  result.update({'liftLow':float((ratio-1-1.96*se)*100),'liftHigh':float((ratio-1+1.96*se)*100)})
 metrics.append(result)
for name,col in [('Night AOV','gmv'),('Night margin / order','cm')]:
 m0,v0=ratio_metric(ctrl,col);m1,v1=ratio_metric(free,col);se=np.sqrt(v0+v1);diff=m1-m0
 metrics.append({'name':name,'control':m0,'free':m1,'difference':diff,'low':float(diff-1.96*se),'high':float(diff+1.96*se),'p':float(2*stats.norm.sf(abs(diff/se))),'lift':(m1/m0-1)*100 if m0 else None})
weekly=[]
for w in range(9,17):
 ns=o.loc[night & o.week.eq(w)].groupby('customer_id').size()
 tmp=a.copy(); tmp['n']=tmp.customer_id.map(ns).fillna(0)
 c0=tmp.loc[tmp.experiment_group.eq('control'),'n']; c1=tmp.loc[tmp.experiment_group.eq('free_delivery'),'n']
 z=welch(c0.to_numpy(),c1.to_numpy());z.update({'week':w,'control':float(c0.mean()),'free':float(c1.mean()),'lift':float((c1.mean()/c0.mean()-1)*100),'orders':int(tmp.n.sum())}); weekly.append(z)
# Test change in absolute treatment effect from first two to last two weeks, using each user's paired change.
early=o.loc[night & o.week.isin([9,10])].groupby('customer_id').size()
late=o.loc[night & o.week.isin([15,16])].groupby('customer_id').size()
u['change']=u.customer_id.map(late).fillna(0)-u.customer_id.map(early).fillna(0)
novelty=welch(u.loc[u.experiment_group.eq('control'),'change'].to_numpy(),u.loc[u.experiment_group.eq('free_delivery'),'change'].to_numpy())
pre=c.execute("SELECT customer_id,count(*) n FROM delivered WHERE placed_ist<TIMESTAMP '2026-09-28' GROUP BY customer_id").fetchdf()
u=u.merge(pre.rename(columns={'n':'preOrders'}),on='customer_id',how='left').fillna({'preOrders':0})
u['tenure']=(pd.Timestamp('2026-09-28')-pd.to_datetime(u.signup_date)).dt.days
balance=[]
for label,col in [('Pre-launch delivered orders / user','preOrders'),('Signup tenure at launch (days)','tenure')]:
 b0=u.loc[u.experiment_group.eq('control'),col];b1=u.loc[u.experiment_group.eq('free_delivery'),col]
 smd=(b1.mean()-b0.mean())/np.sqrt((b0.var(ddof=1)+b1.var(ddof=1))/2)
 balance.append({'name':label,'control':float(b0.mean()),'free':float(b1.mean()),'smd':float(smd),'p':float(stats.ttest_ind(b0,b1,equal_var=False).pvalue)})
citytab=pd.crosstab(u.city,u.experiment_group)
srm=stats.chisquare([len(ctrl),len(free)],f_exp=[21000,21000])
citytest=stats.chi2_contingency(citytab)
experiment={'controlUsers':len(ctrl),'freeUsers':len(free),'metrics':metrics,'weekly':weekly,'balance':balance,'srmP':float(srm.pvalue),'cityBalanceP':float(citytest.pvalue),'cityAssignments':[{'city':city,'control':int(row['control']),'free':int(row['free_delivery'])} for city,row in citytab.iterrows()],'novelty':novelty,'method':'Intent-to-treat; all assigned users including zeros. Welch tests for user means; customer-clustered delta method for AOV and margin/order. Two-sided 95% CIs, no multiplicity correction. Store-night cost allocated by each group’s order share within the store-night.'}
answers=[]
# Queries are parsed from the checked SQL itself, not an external helper.
chunks=(ROOT/'zippto_answers.sql').read_text().split('-- ANSWER QUERIES')[1].split('-- Q')[1:]
for chunk in chunks:
 title,query=chunk.split('\n',1);query=query.strip()
 rows=c.execute(query).fetchdf()
 answers.append({'number':int(title.split('.')[0]),'question':title.split('. ',1)[1],'query':query,'columns':list(rows.columns),'rows':json.loads(rows.to_json(orient='records'))})
quality={'raw':340249,'duplicates':3702,'deduplicated':336547,'tests':900,'cancelled':8661,'refundRows':10005,'delivered':316981,'utc':102224,'cityFixed':102359,'storeNights':896,'emptyStoreNights':0,'normalizedConflicts':0}
OUT.joinpath('dashboard.json').write_text(json.dumps({'filters':filters,'stores':store_cells,'cities':cities,'quality':quality},separators=(',',':')))
OUT.joinpath('experiment.json').write_text(json.dumps(experiment,indent=2))
OUT.joinpath('answers.json').write_text(json.dumps(answers,indent=2))
assert filters['all|night|all|all']['orders']==29343
assert abs(filters['all|night|all|all']['cm']/29343+24.363325)<1e-5
print(json.dumps(experiment,indent=2))
print('Saved:', [(p.name,p.stat().st_size) for p in OUT.iterdir()])
