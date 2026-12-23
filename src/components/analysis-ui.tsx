import { useEffect, useState, type ReactNode } from 'react';
import { Link, useRouterState } from '@tanstack/react-router';
import { ArrowDownToLine, ArrowUpRight, BarChart3, BookOpen, Check, CheckCheck, ChevronRight, CircleHelp, FlaskConical, Layers3, Moon, ShieldCheck, Sparkles, Sun, Table2 } from 'lucide-react';
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from '@/components/ui/select';
import { cities, weeks, type Filters } from '@/lib/analysis';
import reportAsset from '@/assets/zippto_report.pdf.asset.json';

export function Shell({ children }: { children: ReactNode }) {
 const path = useRouterState({ select: s => s.location.pathname });
 const links = [{ to: '/' as const, name: 'Overview', icon: BarChart3 }, { to: '/economics' as const, name: 'Unit economics', icon: Layers3 }, { to: '/experiment' as const, name: 'Experiment', icon: FlaskConical }, { to: '/answers' as const, name: '12 business questions', icon: Table2 }, { to: '/quality' as const, name: 'Data quality', icon: ShieldCheck }, { to: '/report' as const, name: 'CFO memo & report', icon: BookOpen }];
 return <div className="app-shell"><aside className="sidebar"><Link to="/" className="brand"><span className="brand-mark"><Moon size={22} fill="currentColor" /></span><span>zippto<span className="brand-sub">NIGHT OWL ANALYTICS</span></span></Link><div className="workspace"><span className="workspace-icon">Z</span><span>Zippto workspace<small>Business intelligence</small></span><ChevronRight size={14}/></div><div className="nav-label">WORKSPACE</div><nav aria-label="Main navigation">{links.map(l => <Link key={l.to} to={l.to} className={`nav-link ${path === l.to ? 'selected' : ''}`}><l.icon size={18}/>{l.name}{path === l.to && <span className="nav-dot"/>}</Link>)}</nav><div className="sidebar-note"><div><Moon size={17}/> The midnight question</div><p>Growth is good.<br/>Profitable growth is better.</p><Link to="/report">Read the recommendation <ArrowUpRight size={14}/></Link></div><div className="sidebar-bottom"><span className="avatar">AS</span><span>Analysis workspace<small>16-week dataset · v1.1</small></span><CircleHelp size={17}/></div></aside><div className="main-shell"><header className="topbar"><div><span className="crumb-muted">Workspace</span><ChevronRight size={13}/><span>Night Owl</span><span className="project-pill">ANALYSIS</span></div><div><span className="verified-dot"/> Verified dataset <span className="top-divider"/><span className="avatar small">AS</span></div></header><main>{children}</main><footer><span><ShieldCheck size={14}/> Cleaned, delivered orders · All timestamps in IST</span><span>Source: Zippto Night Owl v1.1</span></footer></div></div>;
}
export function PageHeading({ eyebrow, title, description, report = false }: { eyebrow: string; title: string; description: string; report?: boolean }) {
 return <div className="page-heading"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div><a className={report ? 'button primary' : 'button'} href={reportAsset.url} download><ArrowDownToLine size={16}/> Download report</a></div>;
}
export function Panel({ title, subtitle, children, action, className = '' }: { title: string; subtitle?: string; children: ReactNode; action?: ReactNode; className?: string }) {
 return <section className={`panel ${className}`}><div className="panel-heading"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>{children}</section>;
}
export function StatCard({ label, value, detail, tone = '', children }: { label: string; value: string; detail: string; tone?: string; children?: ReactNode }) {
 return <div className={`stat-card ${tone}`}><div className="stat-label">{label}<span>{children ?? <BarChart3 size={15}/>}</span></div><div className="stat-value">{value}</div><div className="stat-detail">{detail}</div></div>;
}
export function FilterBar({ filters, change }: { filters: Filters; change: (next: Filters) => void }) {
 const [ready, setReady] = useState(false); useEffect(() => setReady(true), []);
 const control = (key: keyof Filters, label: string, options: { value: string; label: string }[]) => <div className="filter-control"><label>{label}</label><Select value={filters[key]} onValueChange={v => change({ ...filters, [key]: v })}><SelectTrigger aria-label={label}><SelectValue/></SelectTrigger><SelectContent>{options.map(o => <SelectItem key={o.value} value={o.value}>{o.label}</SelectItem>)}</SelectContent></Select></div>;
 return <div className="filter-bar">{control('city','City',[{value:'all',label:'All cities'},...cities.map(c=>({value:c,label:c}))])}{control('band','Hour band',[{value:'all',label:'Day & night'},{value:'night',label:'Night · 00–04 IST'},{value:'day',label:'Day · 04–24 IST'}])}{control('week','Week',[{value:'all',label:'All launch weeks'},...weeks.map(w=>({value:w,label:`Week ${w}`}))])}{control('group','Experiment group',[{value:'all',label:'Both groups'},{value:'free_delivery',label:'Free delivery'},{value:'control',label:'Control'}])}<button className="reset-button" disabled={!ready} onClick={() => change({city:'all',band:'all',week:'all',group:'all'})}>Reset filters</button>{ready && <span className="sr-only" data-testid="dashboard-ready">Filters ready</span>}</div>;
}
export function Badge({ children, tone = 'green' }: { children: ReactNode; tone?: string }) { return <span className={`badge ${tone}`}>{tone==='green' && <Check size={12}/>} {children}</span>; }
export function Insight({ children }: { children: ReactNode }) { return <div className="insight"><Sparkles size={16}/><span>{children}</span></div>; }
export function BandLabel({ night }: { night: boolean }) { return <span className={`band-label ${night ? 'night' : 'day'}`}>{night ? <Moon size={13}/> : <Sun size={13}/>} {night ? 'Night' : 'Day'}</span>; }
export function Verified() { return <Badge><CheckCheck size={13}/> Independently verified</Badge>; }
