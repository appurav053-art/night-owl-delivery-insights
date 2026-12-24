import { describe, expect, it } from 'vitest';
import { defaults, getSummary, getStores, experiment, sanitizeFilters, perOrder, weeks, cities, getTrend, filterScope } from '@/lib/analysis';
describe('Zippto business definitions and snapshot filters', () => {
 it('keeps 29,343 night orders out of 173,726 launch orders', () => { expect(getSummary(defaults).orders).toBe(173726); expect(getSummary({...defaults,band:'night'}).orders).toBe(29343); });
 it('keeps all 896 store-nights at ₹2,300 without charging day orders', () => { expect(getSummary({...defaults,band:'night'}).store).toBeCloseTo(896*2300,5); expect(getSummary({...defaults,band:'day'}).store).toBe(0); });
 it('attributes refunds to original night and day orders', () => { expect(getSummary({...defaults,band:'night'}).refunds).toBeCloseTo(378998.28,5); expect(getSummary({...defaults,band:'day'}).refunds).toBeCloseTo(1503782.75,5); });
 it('keeps repeat customers over customers with a night order, not over orders', () => {const n=getSummary({...defaults,band:'night'});expect(n.nightCustomers).toBe(8968);expect(n.nightRepeat).toBe(7687);expect(n.nightRepeat/n.nightCustomers*100).toBeCloseTo(85.7159,4);});
 it('reconciles complete calendar costs and counts across group/city/week slices', () => {const total=getSummary(defaults);for(const field of ['orders','gmv','store','cm'] as const){ expect(cities.reduce((sum,city)=>sum+getSummary({...defaults,city})[field],0)).toBeCloseTo(total[field],5);expect(weeks.reduce((sum,week)=>sum+getSummary({...defaults,week})[field],0)).toBeCloseTo(total[field],5);expect(['control','free_delivery'].reduce((sum,group)=>sum+getSummary({...defaults,group})[field],0)).toBeCloseTo(total[field],5);}});
 it('reconciles filtered store drill-down against the selected summary',()=>{const f={city:'Hyderabad',band:'night',week:'16',group:'free_delivery'};const s=getSummary(f);const stores=getStores(f);expect(stores.reduce((n,r)=>n+r.orders,0)).toBe(s.orders);expect(stores.reduce((n,r)=>n+r.cm,0)).toBeCloseTo(s.cm,5);});
 it('keeps zero-order users in experiment denominators',()=>{expect(experiment.controlUsers).toBe(20902);expect(experiment.freeUsers).toBe(21098);const m=experiment.metrics.find(r=>r.name==='Night orders / assigned user');expect(m?.control).toBeCloseTo(13589/20902,10);expect(m?.free).toBeCloseTo(15754/21098,10);});
 it('falls back from invalid URL filters and handles zero denominators',()=>{expect(sanitizeFilters({city:'invalid',band:'invalid',week:'1',group:'invalid'})).toEqual(defaults);expect(perOrder(0,0)).toBe(0);});
});

describe('Trend context and filter scope',()=>{
 it('keeps real eight-week context when selecting one week and a band',()=>{const f={...defaults,week:'16',band:'night'};const t=getTrend(f);expect(t).toHaveLength(8);expect(t[0]?.day).toBe(18008);expect(t[0]?.night).toBe(3946);expect(t[7]?.night).toBe(3538);});
 it('names the selected period and group without implying a filtered report',()=>{expect(filterScope({...defaults,week:'16',group:'control'})).toContain('16–22 Nov 2026');expect(filterScope({...defaults,week:'16',group:'control'})).toContain('Control');});
});
