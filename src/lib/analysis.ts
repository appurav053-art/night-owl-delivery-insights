import snapshot from '@/data/dashboard.json';
import experimentSnapshot from '@/data/experiment.json';
import answerSnapshot from '@/data/answers.json';
export type Filters = { city: string; band: string; week: string; group: string };
export const defaults: Filters = { city: 'all', band: 'all', week: 'all', group: 'all' };
export type Summary = { orders: number; gmv: number; netGmv: number; refunds: number; discount: number; revenue: number; rider: number; packaging: number; store: number; cm: number; onTime: number; nightOrders: number; nightCustomers: number; nightRepeat: number };
const summaries: Record<string, Summary> = snapshot.filters;
export const cities = snapshot.cities;
export const quality = snapshot.quality;
export const experiment = experimentSnapshot;
export const answers = answerSnapshot;
export const weeks = Array.from({ length: 8 }, (_, i) => String(i + 9));
export function sanitizeFilters(s: { city?: string; band?: string; week?: string; group?: string }): Filters {
 return { city: cities.includes(s.city ?? '') ? s.city! : 'all', band: ['night', 'day'].includes(s.band ?? '') ? s.band! : 'all', week: weeks.includes(s.week ?? '') ? s.week! : 'all', group: ['free_delivery', 'control'].includes(s.group ?? '') ? s.group! : 'all' };
}
export function getSummary(f: Filters): Summary {
 const row = summaries[[f.city, f.band, f.week, f.group].join('|')];
 if (!row) throw new Error('Unknown analysis filter combination');
 return row;
}
export function getTrend(f: Filters) {
 return weeks.map(week => ({ week, day: getSummary({ ...f, week, band: 'day' }).orders, night: getSummary({ ...f, week, band: 'night' }).orders }));
}
export function filterScope(f: Filters) {
 const dates = ['28 Sep–4 Oct', '5–11 Oct', '12–18 Oct', '19–25 Oct', '26 Oct–1 Nov', '2–8 Nov', '9–15 Nov', '16–22 Nov'];
 const period = f.week === 'all' ? '28 Sep–22 Nov 2026' : `Week ${f.week} · ${dates[Number(f.week)-9] ?? ''} 2026`;
 return `${f.city === 'all' ? 'All cities' : f.city} · ${f.band === 'all' ? 'Day & night' : f.band === 'night' ? 'Night (00:00–04:00 IST)' : 'Day (04:00–24:00 IST)'} · ${period} · ${f.group === 'all' ? 'Both groups' : f.group === 'control' ? 'Control' : 'Free delivery'}`;
}
export function getStores(f: Filters) {
 const grouped = new Map<string, { storeId: string; city: string; orders: number; gmv: number; cm: number }>();
 for (const cell of snapshot.stores) {
  if ((f.city !== 'all' && cell.city !== f.city) || (f.band !== 'all' && cell.band !== f.band) || (f.week !== 'all' && cell.week !== f.week) || (f.group !== 'all' && cell.group !== f.group)) continue;
  const row = grouped.get(cell.storeId) ?? { storeId: cell.storeId, city: cell.city, orders: 0, gmv: 0, cm: 0 };
  row.orders += cell.orders; row.gmv += cell.gmv; row.cm += cell.cm; grouped.set(cell.storeId, row);
 }
 return Array.from(grouped.values()).sort((a, b) => b.orders - a.orders);
}
export const number = (n: number) => new Intl.NumberFormat('en-IN').format(n);
export const money = (n: number, digits = 2) => `${n < 0 ? '−' : ''}₹${Math.abs(n).toLocaleString('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits })}`;
export const compactMoney = (n: number) => Math.abs(n) >= 1e7 ? `${n < 0 ? '−' : ''}₹${(Math.abs(n)/1e7).toFixed(2)} Cr` : Math.abs(n) >= 1e5 ? `${n < 0 ? '−' : ''}₹${(Math.abs(n)/1e5).toFixed(2)} L` : money(n);
export const pct = (n: number) => `${n.toFixed(2)}%`;
export const perOrder = (total: number, orders: number) => orders ? total / orders : 0;
export const pValue = (n: number) => n < .0001 ? '< 0.0001' : n.toFixed(4);
export function metadata(title: string, description: string) { return { meta: [{ title: `${title} | Zippto Night Owl` }, { name: 'description', content: description }, { property: 'og:title', content: `${title} | Zippto Night Owl` }, { property: 'og:description', content: description }, { property: 'og:type', content: 'website' }, { name: 'twitter:card', content: 'summary_large_image' }] }; }
