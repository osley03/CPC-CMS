import { workspaceModules, workspaceHome, workspaceTitle, workspacePath } from "./workspaces";
import { useEffect, useState, type FormEvent, type ReactNode } from 'react';
import { createRoot } from 'react-dom/client';
import { QueryClient, QueryClientProvider, useQuery, useQueryClient } from '@tanstack/react-query';
import { BrowserRouter, Link, Navigate, Route, Routes, useParams, useLocation, useNavigate, useSearchParams, NavLink } from 'react-router-dom';
import { ArrowUpRight, Bell, BookOpen, CalendarDays, ChartNoAxesCombined, ChevronDown, ClipboardList, Eye, EyeOff, FilePlus, FileText, FolderOpen, LayoutDashboard, ListChecks, LogOut, Menu, MessagesSquare, PanelLeftClose, Scale, Search, Settings, ShieldCheck, UserRound, X } from 'lucide-react';

import { api, type Complaint, type ComplaintPage, type Detail, type Metrics, type User } from './api';
import './styles.css';
import { Escalations } from './Escalations';
import { Investigation } from './Investigation';
import { Assessment } from './Assessment';
import { CaseActivity } from './CaseActivity';
import { AccountRecovery } from './AccountRecovery';
import { Evidence } from './Evidence';
import { ComplaintWizard } from './ComplaintWizard';
import { Notices } from './Notices';
import { Editorial, Operations, ResourceArticle, Resources } from './PublicServices';
import { CaseDisclosures, OrganisationManager } from './Partners';
import { CaseControl } from './CaseControl';
import { Remedies } from './Remedies';
import { Administration } from './Administration';
import { Recalls } from './Recalls';
import { AccountProfile, AssistedIntake } from './AccountProfile';
import { Advisory } from './Advisory';
import { InitialAdmin } from './InitialAdmin';
import { AdministratorAccess } from './AdministratorAccess';
import { CaseLegal, NoticeTemplates } from './Legal';
import { Mediation } from './Mediation';
import { WorkQueue } from './WorkQueue';
import { Committees } from './Committees';
import { Conflicts } from './Conflicts';
import { Appointments } from './Appointments';
import { ConsumerRecord, ConsumerRegistry } from './ConsumerRegistry';
import { ConsumerFeedback } from './ConsumerFeedback';
import { Approvals } from './Approvals';
import { ApprovalsInbox } from './ApprovalsInbox';

const sessionKey = ['session'];
const statuses: Record<string, string> = {
  submitted: 'Submitted', accepted: 'Accepted', rejected: 'Rejected', assigned: 'Assigned',
  investigating: 'Investigating', proposed: 'Resolution proposed', approved: 'Remedy approved',
  verified: 'Remedy verified', closed: 'Closed',
};
const provinces: Record<string, string> = {
  harare: 'Harare', bulawayo: 'Bulawayo', manicaland: 'Manicaland', masvingo: 'Masvingo',
  midlands: 'Midlands', 'mash-central': 'Mashonaland Central', 'mash-east': 'Mashonaland East',
  'mash-west': 'Mashonaland West', 'mat-north': 'Matabeleland North', 'mat-south': 'Matabeleland South',
};
const date = (value: string) => new Intl.DateTimeFormat('en-GB', {
  dateStyle: 'medium', timeZone: 'Africa/Harare',
}).format(new Date(value));
const moduleIcons: Record<string, typeof LayoutDashboard> = {
  '/dashboard': LayoutDashboard, '/complaints': FolderOpen, '/complaints/new': FilePlus,
  '/track': Search,
  '/messages': MessagesSquare, '/appointments': CalendarDays, '/tasks': ListChecks,
  '/outcomes': ClipboardList,
  '/reports': ChartNoAxesCombined, '/recalls': Bell, '/editorial': BookOpen,
  '/consumer-registry': UserRound,
  '/consumer-feedback': ClipboardList,
  '/organisations': FolderOpen, '/committees': ClipboardList, '/legal-templates': FileText, '/administration': Settings,
  '/resources': BookOpen, '/notifications': Bell, '/profile': UserRound,
};

function Failure({ error }: { error: unknown }) {
  return error ? <p role="alert" className="error">{error instanceof Error ? error.message : 'An error occurred.'}</p> : null;
}

function Landing({ user }: { user: User | null }) {
  return <>
    <section className="hero">
      <div className="hero-content">
        <p className="eyebrow">Consumer protection · Zimbabwe</p>
        <h1>Raise a concern.<br/>Follow it through.</h1>
        <p>Submit a consumer complaint and follow its progress from registration to outcome.</p>
        <div className="actions">
          <Link className="button gold" to={user ? '/complaints/new' : '/register'}>Lodge a complaint <ArrowUpRight size={18}/></Link>
          <Link className="button outline" to={user ? '/complaints' : '/login'}>Track my complaints</Link>
        </div>
      </div>
      <div className="hero-mark" aria-hidden="true"><Scale size={180} strokeWidth={0.65}/></div>
    </section>
    <section className="overview">
      <h2>How the complaint process works</h2>
      <div className="tiles">
        <article><FileText/><h3>Submit your complaint</h3><p>Tell us about the supplier, what happened and the outcome you’re seeking.</p></article>
        <article><ClipboardList/><h3>Follow the review</h3><p>Use your complaint reference to locate the record and see its status history.</p></article>
        <article><ShieldCheck/><h3>Check the outcome</h3><p>Return to your account to see when a remedy has been approved and verified.</p></article>
      </div>
    </section>
  </>;
}

function Account({ registration = false, administrator = false }: { registration?: boolean; administrator?: boolean }) {
  const client = useQueryClient();
  const [notice, setNotice] = useState("");
  const [needsMfa, setNeedsMfa] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const [showPassword, setShowPassword] = useState(false);
  // Never leave a password in a rendered field while an administrator completes MFA.
  // The short-lived copy is kept only in component memory for the second request.
  const [pendingCredentials, setPendingCredentials] = useState<Record<string, FormDataEntryValue> | null>(null);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError(null);
    const values = Object.fromEntries(new FormData(form));
    if (registration && values.password !== values.confirm_password) {
      setError(new Error('Passwords do not match.'));
      setBusy(false);
      return;
    }
    try {
      if (registration) {
        const result = await api<{detail: string}>('register/', values);
        setNotice(result.detail);
      } else {
        const credentials = needsMfa ? {...pendingCredentials, otp: values.otp} : values;
        const result = await api<{user: User} | {mfa_required: true}>('login/', {...credentials, portal: administrator ? 'administrator' : 'consumer'});
        if ('mfa_required' in result) {
          setPendingCredentials(values);
          form.reset();
          setNeedsMfa(true);
          return;
        }
        const session = result;
        form.reset();
        setPendingCredentials(null);
        setNeedsMfa(false);
        client.removeQueries({ predicate: query => query.queryKey[0] !== 'session' });
        client.setQueryData(sessionKey, session);
      }
    } catch (error) { setError(error); } finally { setBusy(false); }
  }
  return <section className="panel narrow">
    <h1>{registration ? 'Create a consumer account' : administrator ? 'Administrator sign in' : 'Consumer sign in'}</h1>
    {notice && <p role="status">{notice}</p>}
    <form onSubmit={submit}>
      {needsMfa ? <><p className="hint">Credentials accepted. Enter the current code from your authenticator. This browser will be trusted for 30 days after you sign in.</p><label>Authenticator code <input name="otp" autoComplete="one-time-code" inputMode="numeric" pattern="[0-9]{6}" maxLength={6} autoFocus required/></label></> : <>
        {registration && <>
          <label>First name <input name="first_name" autoComplete="given-name" maxLength={150} required/></label>
          <label>Surname <input name="last_name" autoComplete="family-name" maxLength={150} required/></label>
          <label>National ID number <input name="national_id_number" autoComplete="off" placeholder="63-123456 X63" pattern="[0-9]{2}-[0-9]{6}\s?[A-Za-z][0-9]{2}" maxLength={13} required/><small>Enter the ID number shown on your national identity document.</small></label>
        </>}
        <label>Email address <input type="email" name="email" autoComplete="username" maxLength={150} required/></label>
        <label>Password <span className="password-input"><input type={showPassword ? 'text' : 'password'} name="password" autoComplete={registration ? 'new-password' : 'current-password'} minLength={registration ? 8 : undefined} maxLength={256} required/><button type="button" className="password-toggle" onClick={() => setShowPassword(visible => !visible)} aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? <EyeOff size={18}/> : <Eye size={18}/>}</button></span>{registration && <small>Use 8+ characters with uppercase, lowercase, number and symbol.</small>}</label>
        {registration && <label>Confirm password <input type={showPassword ? 'text' : 'password'} name="confirm_password" autoComplete="new-password" minLength={8} maxLength={256} required/></label>}
      </>}
      <Failure error={error}/>
      <button disabled={busy || Boolean(notice)}>{registration ? 'Create account' : 'Sign in'}</button>
      {!administrator && <Link to={registration ? '/login' : '/register'}>{registration ? 'Already have an account?' : 'Create a consumer account'}</Link>}
      {!registration && <Link to="/recovery-email">Forgot your password?</Link>}
      {!administrator && <Link to="/verification-email">Resend code</Link>}
    </form>
  </section>;
}

type DashboardAnalytics = {start: string; end: string; by_status: {status: string; count: number}[]; by_province: {province: string; count: number}[]; daily: {day: string; count: number}[]};
type DashboardQueueEntry = {id: number; reference: string; subject: string; body: string; kind: string; created_at: string; due_at: string | null; end_at: string | null; completed_at: string | null; cancelled_at: string | null; author: string};
type DashboardNotice = {id: number; reference: string; subject: string; created_at: string; read_at: string | null};

function DataBars({title, items}: {title: string; items: {label: string; count: number}[]}) {
  const maximum = Math.max(1, ...items.map(item => item.count));
  return <section className="panel chart-panel"><h2>{title}</h2>{items.length ? <ul className="data-bars">{items.map(item => <li key={item.label}><span>{item.label}</span><span className="bar-track"><i style={{width: `${(item.count / maximum) * 100}%`}}/></span><strong>{item.count}</strong></li>)}</ul> : <p>No complaints in this period.</p>}</section>;
}

function ConsumerDashboard({ user }: { user: User }) {
  const today = new Intl.DateTimeFormat('en-ZW', { dateStyle: 'full', timeZone: 'Africa/Harare' }).format(new Date());
  const name = user.username.split('@')[0].replace(/[._-]+/g, ' ');
  const complaints = useQuery({queryKey: ['consumer-dashboard-complaints', user.username], queryFn: () => api<ComplaintPage>('complaints/?page=1&ordering=-updated_at')});
  const metrics = useQuery({queryKey: ['metrics', user.username], queryFn: () => api<Metrics>('complaints/metrics/')});
  const messages = useQuery({queryKey: ['consumer-dashboard-messages', user.username], queryFn: () => api<{results: DashboardQueueEntry[]}>('queues/messages/')});
  const appointments = useQuery({queryKey: ['consumer-dashboard-appointments', user.username], queryFn: () => api<{results: DashboardQueueEntry[]}>('queues/appointments/')});
  const outcomes = useQuery({queryKey: ['consumer-dashboard-outcomes', user.username], queryFn: () => api<{results: DashboardQueueEntry[]}>('queues/outcomes/')});
  const notices = useQuery({queryKey: ['consumer-dashboard-notices', user.username], queryFn: () => api<{results: DashboardNotice[]}>('notices/?page=1')});
  const mostRecentActive = complaints.data?.results.find(row => !['closed', 'rejected', 'verified'].includes(row.status));
  const actionItems = [...(messages.data?.results ?? []), ...(appointments.data?.results ?? []), ...(outcomes.data?.results ?? [])]
    .filter(entry => !entry.completed_at && !entry.cancelled_at).sort((left, right) => new Date(right.created_at).getTime() - new Date(left.created_at).getTime());
  const stages = ['submitted', 'accepted', 'assigned', 'investigating', 'proposed', 'approved', 'verified', 'closed'];
  const activeStage = mostRecentActive ? Math.max(0, stages.indexOf(mostRecentActive.status)) : -1;
  return <section>
    <div className="section-head"><div><p className="eyebrow">Consumer portal · {today}</p><h1>Welcome back, {name}</h1><p>Manage your complaints, respond to CPC requests and follow each outcome from submission to closure.</p></div><div className="actions"><Link className="button" to="/complaints/new">Lodge complaint</Link><Link className="button outline" to="/complaints">Track complaints</Link></div></div>
    <Failure error={metrics.error || complaints.error}/>
    {(metrics.isPending || complaints.isPending) && <p role="status">Loading your complaint summary…</p>}
    {metrics.data && <div className="metrics consumer-metrics">
      <Link className="panel metric-link" to="/complaints"><span>Total complaints</span><strong>{metrics.data.total}</strong></Link>
      <Link className="panel metric-link" to="/complaints?status=investigating"><span>Active complaints</span><strong>{metrics.data.active}</strong></Link>
      <Link className="panel metric-link" to="/messages"><span>Awaiting my response</span><strong>{messages.data?.results.filter(item => item.kind === 'information_request').length ?? 0}</strong></Link>
      <Link className="panel metric-link" to="/complaints?status=verified"><span>Resolved complaints</span><strong>{metrics.data.resolved}</strong></Link>
    </div>}
    {mostRecentActive && <section className="panel consumer-progress"><div className="section-head"><div><h2>Latest complaint progress</h2><p><Link to={'/complaints/' + mostRecentActive.reference}>{mostRecentActive.reference} · {mostRecentActive.subject}</Link></p></div><span className="status">{statuses[mostRecentActive.status] ?? mostRecentActive.status}</span></div><ol className="progress-stages">{stages.map((stage, index) => <li key={stage} className={index < activeStage ? 'complete' : index === activeStage ? 'current' : ''}><span>{index < activeStage ? '✓' : index + 1}</span><strong>{statuses[stage] ?? stage}</strong></li>)}</ol>{mostRecentActive.due_at && <p className="hint">Current target date: {date(mostRecentActive.due_at)}</p>}</section>}
    <div className="dashboard-split"><section className="panel"><div className="section-head"><div><h2>Action required</h2><p>Items that need your response or confirmation.</p></div><Link to="/messages">View all</Link></div>{actionItems.length ? <ul className="case-entries">{actionItems.slice(0, 5).map(item => <li key={`${item.kind}-${item.id}`}><span className="status">{item.kind.replaceAll('_', ' ')}</span><Link to={'/complaints/' + item.reference}>{item.subject}</Link><small>{item.due_at ? `Due ${date(item.due_at)}` : `Updated ${date(item.created_at)}`}</small></li>)}</ul> : <p>No consumer action is currently required.</p>}</section>
      <section className="panel"><div className="section-head"><div><h2>Recent messages</h2><p>Latest correspondence linked to your complaints.</p></div><Link to="/messages">Open messages</Link></div>{messages.data?.results.length ? <ul className="case-entries">{messages.data.results.slice(0, 4).map(item => <li key={item.id}><Link to={'/complaints/' + item.reference}>{item.subject}</Link><small>{item.author} · {date(item.created_at)}</small></li>)}</ul> : <p>No messages yet.</p>}</section></div>
    <div className="dashboard-split"><section className="panel"><div className="section-head"><div><h2>Recent complaints</h2><p>Your most recently updated complaint records.</p></div><Link to="/complaints">View all</Link></div>{complaints.data?.results.length ? <ul className="case-entries">{complaints.data.results.slice(0, 5).map(item => <li key={item.reference}><span className="status">{statuses[item.status] ?? item.status}</span><Link to={'/complaints/' + item.reference}>{item.subject}</Link><small>{item.reference} · Updated {date(item.updated_at)}</small></li>)}</ul> : <p>You have not lodged a complaint yet. <Link to="/complaints/new">Lodge your first complaint</Link>.</p>}</section>
      <section className="panel"><div className="section-head"><div><h2>Appointments & notifications</h2></div><Link to="/appointments">Appointments</Link></div>{appointments.data?.results.length ? <ul className="case-entries">{appointments.data.results.slice(0, 2).map(item => <li key={item.id}><Link to={'/complaints/' + item.reference}>{item.subject}</Link><small>{item.end_at ? date(item.end_at) : date(item.created_at)}</small></li>)}</ul> : <p>No upcoming appointments.</p>}{notices.data?.results.length ? <><h3>Latest notifications</h3><ul className="case-entries">{notices.data.results.slice(0, 2).map(item => <li key={item.id}><Link to={'/complaints/' + item.reference}>{item.subject}</Link><small>{date(item.created_at)}</small></li>)}</ul></> : <p className="hint">No recent notifications.</p>}</section></div>
  </section>;
}

function TrackComplaint({ user }: { user: User }) {
  const [params, setParams] = useSearchParams();
  const reference = params.get('reference') ?? '';
  const result = useQuery({
    queryKey: ['track-complaint', user.username, reference],
    queryFn: () => api<ComplaintPage>('complaints/?reference=' + encodeURIComponent(reference) + '&page=1'),
    enabled: Boolean(reference.trim()),
  });
  const stages = ['submitted', 'accepted', 'assigned', 'investigating', 'proposed', 'approved', 'verified', 'closed'];
  return <section className="narrow"><div className="section-head"><div><p className="eyebrow">Consumer portal</p><h1>Track a complaint</h1><p>Enter a complaint reference from your own account to view its current stage and next action.</p></div></div>
    <section className="panel"><form className="track-form" onSubmit={event => { event.preventDefault(); const value = String(new FormData(event.currentTarget).get('reference') ?? '').trim(); setParams(value ? {reference: value} : {}); }}><label>Complaint reference <input name="reference" defaultValue={reference} placeholder="For example, CPC-..." required maxLength={80}/></label><button><Search size={17}/>Track complaint</button></form></section>
    {result.isPending && <p role="status">Finding your complaint…</p>}<Failure error={result.error}/>
    {result.data && (result.data.results.length ? result.data.results.map(complaint => { const current = Math.max(0, stages.indexOf(complaint.status)); return <section className="panel consumer-progress" key={complaint.reference}><div className="section-head"><div><p className="reference">{complaint.reference}</p><h2>{complaint.subject}</h2><p>{complaint.supplier}</p></div><span className="status">{statuses[complaint.status] ?? complaint.status}</span></div><ol className="progress-stages">{stages.map((stage, index) => <li key={stage} className={index < current ? 'complete' : index === current ? 'current' : ''}><span>{index < current ? '✓' : index + 1}</span><strong>{statuses[stage] ?? stage}</strong></li>)}</ol><p>{complaint.due_at ? `Current target date: ${date(complaint.due_at)}.` : 'A CPC administrator will provide the next target date when the case is assessed.'}</p><Link className="button" to={'/complaints/' + complaint.reference}>Open full complaint timeline</Link></section>; }) : <section className="panel"><h2>No matching complaint</h2><p>Check the reference and try again. For privacy, only complaints belonging to your signed-in account can be tracked here.</p><Link to="/complaints">View all my complaints</Link></section>)}</section>;
}

function AdministratorDashboard({ user, management = false }: { user: User; management?: boolean }) {
  const isAdministrator = true;
  const savedFilterKey = `icpcms-complaint-filter-${user.username}`;
  const today = new Intl.DateTimeFormat('en-ZW', { dateStyle: 'full', timeZone: 'Africa/Harare' }).format(new Date());
  const name = user.username.split('@')[0].replace(/[._-]+/g, ' ');
  const [page, setPage] = useState(1);
  const [analyticsFilters, setAnalyticsFilters] = useState('');
  const [searchParams, setSearchParams] = useSearchParams();
  const [savedFilter, setSavedFilter] = useState<{search: string; reference: string; status: string; ordering: string} | null>(() => {
    try { return JSON.parse(localStorage.getItem(savedFilterKey) ?? 'null'); } catch { return null; }
  });
  const columnKey = `icpcms-complaint-columns-${user.username}`;
  const [visibleColumns, setVisibleColumns] = useState<Record<string, boolean>>(() => {
    try { return {...{supplier: true, status: true, assigned: true, target: true, submitted: true}, ...JSON.parse(localStorage.getItem(columnKey) ?? '{}')}; } catch { return {supplier: true, status: true, assigned: true, target: true, submitted: true}; }
  });
  const toggleColumn = (column: string) => setVisibleColumns(current => { const next = {...current, [column]: !current[column]}; localStorage.setItem(columnKey, JSON.stringify(next)); return next; });
  const search = searchParams.get('search') ?? '';
  const reference = searchParams.get('reference') ?? '';
  const status = searchParams.get('status') ?? '';
  const ordering = searchParams.get('ordering') ?? '-created_at';
  const params = new URLSearchParams({ page: String(page), search, status, reference, ordering });
  const list = useQuery({ queryKey: ['complaints', user.username, params.toString()], queryFn: () => api<ComplaintPage>('complaints/?' + params) });
  const metrics = useQuery({ queryKey: ['metrics', user.username], queryFn: () => api<Metrics>('complaints/metrics/') });
  const analytics = useQuery({queryKey: ['complaint-dashboard', user.username, analyticsFilters], queryFn: () => api<DashboardAnalytics>('complaints/dashboard/?' + analyticsFilters)});
  const priorityQueue = isAdministrator ? 'priority' : 'messages';
  const queue = useQuery({queryKey: ['dashboard-queue', user.username, priorityQueue], queryFn: () => api<{results: {id: number; reference: string; subject: string; kind: string}[]}>('queues/' + priorityQueue + '/')});
  return <section>
    <div className="section-head">
      <div><p className="eyebrow">Administrator portal · {today}</p><h1>{management ? 'Complaints management' : 'Operational dashboard'}</h1><p>{management ? 'Search, filter, export and open complaint records for operational action.' : 'Review incoming complaints, assignments, active cases and institutional actions.'}</p></div>
      <div className="actions">{isAdministrator ? <><Link className="button" to="/assisted-intake">Register complaint</Link><Link className="button outline" to="/complaints">View complaints</Link></> : <><Link className="button" to="/complaints/new">Lodge complaint</Link><Link className="button outline" to="/complaints">Track complaints</Link></>}</div>
    </div>
    {!management && <><Failure error={metrics.error}/>
    {metrics.isPending && <p role="status">Loading summary…</p>}
    {metrics.data && <div className="metrics">{Object.entries(metrics.data).map(([label, value]) => <Link className="panel metric-link" key={label} to={label === 'submitted' ? '/complaints?status=submitted' : label === 'resolved' ? '/complaints?status=verified' : label === 'closed' ? '/complaints?status=closed' : '/complaints'}><span>{label.replace(/^./, character => character.toUpperCase())}</span><strong>{value}</strong></Link>)}</div>}
    {queue.data && <section className="panel"><div className="section-head"><div><h2>{isAdministrator ? 'Urgent attention' : 'Action required'}</h2><p>{isAdministrator ? 'Overdue complaints and unassigned incoming cases requiring immediate review.' : 'Recent messages and information requests connected to your complaints.'}</p></div><Link to={isAdministrator ? '/complaints' : '/messages'}>View all</Link></div>
      {queue.data.results.length ? <ul className="case-entries">{queue.data.results.slice(0, 5).map(item => <li key={item.id}><span className="status">{item.kind.replaceAll('_', ' ')}</span><Link to={'/complaints/' + item.reference}>{item.subject}</Link></li>)}</ul> : <p>No outstanding items.</p>}
    </section>}
    <section className="analytics-section"><div className="section-head"><div><h2>Complaint trends</h2><p>Charts use complaint records within the selected reporting period.</p></div></div>
      <form className="filters" onSubmit={event => { event.preventDefault(); const values = new FormData(event.currentTarget); const parameters = new URLSearchParams(); for (const [key, value] of values) if (value) parameters.set(key, String(value)); setAnalyticsFilters(parameters.toString()); }}>
        <label>From <input type="date" name="start"/></label><label>Through <input type="date" name="end"/></label><button>Apply date range</button>
      </form>
      {analytics.isPending && <p role="status">Loading complaint trends…</p>}{analytics.error && <Failure error={analytics.error}/>} {analytics.data && <><p className="hint">{analytics.data.start} to {analytics.data.end}</p><div className="chart-grid"><DataBars title="Complaints received over time" items={analytics.data.daily.map(item => ({label: date(item.day), count: item.count}))}/><DataBars title="Complaints by status" items={analytics.data.by_status.map(item => ({label: statuses[item.status] ?? item.status, count: item.count}))}/><DataBars title="Complaints by province" items={analytics.data.by_province.map(item => ({label: provinces[item.province] ?? item.province, count: item.count}))}/></div></>}
    </section></>}
    <div className="panel">
      <form className="filters" onSubmit={event => {
        event.preventDefault();
        const values = new FormData(event.currentTarget);
        setSearchParams({search: String(values.get('search') ?? ''), reference: String(values.get('reference') ?? ''), status: String(values.get('status') ?? ''), ordering: String(values.get('ordering') ?? '-created_at')});
        setPage(1);
      }}>
        <label>Search <input name="search" defaultValue={search} placeholder="Subject, supplier or description"/></label>
        <label>Reference <input name="reference" defaultValue={reference} placeholder="Full or partial reference"/></label>
        <label>Status <select name="status" value={status} onChange={event => setSearchParams({search, reference, status: event.target.value, ordering})}><option value="">All statuses</option>{Object.entries(statuses).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</select></label>
        <label>Sort <select name="ordering" value={ordering} onChange={event => setSearchParams({search, reference, status, ordering: event.target.value})}><option value="-created_at">Newest submitted</option><option value="created_at">Oldest submitted</option><option value="-updated_at">Recently updated</option><option value="subject">Subject A–Z</option><option value="supplier">Supplier A–Z</option><option value="status">Status</option></select></label>
        <button><Search size={16}/> Search</button><button type="button" className="secondary-button" onClick={() => { const next = {search, reference, status, ordering}; localStorage.setItem(savedFilterKey, JSON.stringify(next)); setSavedFilter(next); }}>Save filter</button>{isAdministrator && <a className="button secondary-button" href={'/api/v1/complaints/export/?' + new URLSearchParams({search, reference, status, ordering})}>Export CSV</a>}
      </form>
      {savedFilter && <p className="hint">Saved filter available. <button type="button" className="link-button" onClick={() => { setSearchParams(savedFilter); setPage(1); }}>Apply saved filter</button> · <button type="button" className="link-button" onClick={() => { localStorage.removeItem(savedFilterKey); setSavedFilter(null); }}>Remove</button></p>}
      <details className="column-controls"><summary>Visible columns</summary>{[['supplier', 'Supplier'], ['status', 'Status'], ['assigned', 'Assigned administrator'], ['target', 'Target date'], ['submitted', 'Submitted']].map(([key, label]) => <label key={key}>{label}<input type="checkbox" checked={visibleColumns[key]} onChange={() => toggleColumn(key)}/></label>)}</details>
      <Failure error={list.error}/>
      {list.isPending && <p role="status">Loading complaints…</p>}
      {list.data && (list.data.results.length ? <>
        <div className="table-scroll"><table><thead><tr><th scope="col">Complaint</th>{visibleColumns.supplier && <th scope="col">Supplier</th>}{visibleColumns.status && <th scope="col">Status</th>}{visibleColumns.assigned && <th scope="col">Assigned administrator</th>}{visibleColumns.target && <th scope="col">Target date</th>}{visibleColumns.submitted && <th scope="col">Submitted</th>}</tr></thead><tbody>
          {list.data.results.map(row => <tr key={row.reference}><td><Link to={'/complaints/' + row.reference}>{row.subject}</Link><small>{row.reference}</small></td>{visibleColumns.supplier && <td>{row.supplier}</td>}{visibleColumns.status && <td><span className="status">{statuses[row.status]}</span></td>}{visibleColumns.assigned && <td>{row.assigned_administrator ?? 'Unassigned'}</td>}{visibleColumns.target && <td>{row.due_at ? date(row.due_at) : '—'}</td>}{visibleColumns.submitted && <td>{date(row.created_at)}</td>}</tr>)}
        </tbody></table></div>
        <div className="pagination"><button disabled={!list.data.previous} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page} · {list.data.count} records</span><button disabled={!list.data.next} onClick={() => setPage(page + 1)}>Next</button></div>
      </> : <p>No complaints match your search.</p>)}
    </div>
  </section>;
}

function Dashboard({ user, management = false }: { user: User; management?: boolean }) {
  return user.roles.includes('administrator') ? <AdministratorDashboard user={user} management={management}/> : <ConsumerDashboard user={user}/>;
}

function ComplaintDetail({ user }: { user: User }) {
  const { reference } = useParams();
  const client = useQueryClient();
  const key = ['complaint', user.username, reference];
  const result = useQuery({ queryKey: key, queryFn: () => api<Detail>('complaints/' + reference + '/') });
  const [target, setTarget] = useState('');
  const [workspaceTab, setWorkspaceTab] = useState('overview');
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);
  const record = result.data;
  if (!record) return <>{result.isPending && <p role="status">Loading complaint…</p>}<Failure error={result.error}/></>;
  async function advance(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    setBusy(true);
    setError(null);
    try {
      await api('complaints/' + reference + '/advance/', values);
      form.reset();
      setTarget('');
      await Promise.all([client.invalidateQueries({queryKey: key}), client.invalidateQueries({queryKey: ['complaints']}), client.invalidateQueries({queryKey: ['metrics']}), client.invalidateQueries({queryKey: ['activity', user.username, reference]})]);
    } catch (error) { setError(error); } finally { setBusy(false); }
  }
  const noteRequired = ['rejected', 'proposed', 'verified', 'closed'].includes(target);
  return <section>
    <Link to="/complaints">Complaints</Link><h1>{record.subject}</h1><p className="reference">{record.reference}</p><div className="case-header-meta"><span className="status">{statuses[record.status]}</span><span>Submitted {date(record.created_at)}</span><span>{Math.max(0, Math.floor((Date.now() - new Date(record.created_at).getTime()) / 86_400_000))} days open</span>{record.due_at && <span>Target date {date(record.due_at)}</span>}<span>{record.assigned_administrator ? `Assigned to ${record.assigned_administrator}` : 'Awaiting administrator assignment'}</span></div>
    <p><a href={"/api/v1/complaints/" + record.reference + "/acknowledgement/"} download>Download acknowledgement (PDF)</a>{user.permissions.includes('complaint_operations') && <> · <a href={"/api/v1/complaints/" + record.reference + "/summary-document/"} download>Generate controlled case summary (PDF)</a></>}</p>
    <nav className="workspace-tabs" aria-label="Complaint workspace sections">{[['overview', 'Overview'], ['details', 'Complaint details'], ['evidence', 'Evidence'], ['investigation', 'Investigation'], ['communications', 'Communications'], ['resolution', 'Resolution'], ['tasks', 'Tasks & follow-ups'], ['activity', 'Activity history']].map(([value, label]) => <button type="button" key={value} className={workspaceTab === value ? 'active' : ''} onClick={() => setWorkspaceTab(value)}>{label}</button>)}</nav>
    {workspaceTab === 'overview' && <div className="detail-grid">
      <div className="panel"><span className="status">{statuses[record.status]}</span><h2>Complaint details</h2>
        <dl><dt>Supplier</dt><dd>{record.supplier}</dd><dt>Province</dt><dd>{provinces[record.province]}</dd><dt>Description</dt><dd>{record.description}</dd><dt>Requested remedy</dt><dd>{record.requested_remedy}</dd></dl>
      </div>
      <div className="panel"><h2>Status history</h2><ol className="timeline">{record.timeline.map((item, index) => <li key={index}><strong>{statuses[item.after]}</strong><small>{date(item.created_at)}{item.actor__username && " · " + item.actor__username}</small>{item.public_summary && <p>{item.public_summary}</p>}{item.note && <p>{item.note}</p>}{item.after === "assigned" && item.officer__username && <small>Assigned to {item.officer__username}</small>}</li>)}</ol></div>
    </div>}
    {workspaceTab === 'details' && Object.keys(record.submission_details).length > 0 && <details open className="panel workflow">
      <summary>Submitted form details</summary>
      <dl>{Object.entries(record.submission_details).filter(([, value]) => value !== null && value !== "").map(([name, value]) => <div key={name}>
        <dt>{name.replaceAll("_", " ").replace(/^./, first => first.toUpperCase())}</dt><dd>{value === true ? "Yes" : value === false ? "No" : value}</dd>
      </div>)}</dl>
    </details>}
    {workspaceTab === 'investigation' && <>{record.can_read_assessments && <Assessment reference={record.reference} username={user.username} status={record.status}/>}{record.can_read_investigation && <Investigation reference={record.reference} username={user.username} status={record.status}/>}{record.can_use_advice && <Advisory reference={record.reference} username={user.username} canReview={record.can_review_advice}/>}</>}
    {workspaceTab === 'communications' && <><CaseActivity key={'communications-' + record.reference} reference={record.reference} username={user.username} kinds={['message', 'information_request', 'information_response', 'supplier_response', 'mediation', 'appointment']}/>{record.can_access_mediation && <Mediation endpoint={"complaints/" + record.reference + "/mediation/"} username={user.username}/>}</>}
    {workspaceTab === 'resolution' && <><Remedies reference={record.reference} username={user.username} status={record.status}/>{user.permissions.includes('complaint_operations') && <Approvals reference={record.reference} username={user.username}/>} {record.can_access_legal && <CaseLegal reference={record.reference} username={user.username}/>}</>}
    {workspaceTab === 'tasks' && <>{record.can_control && <CaseControl reference={record.reference} username={user.username} status={record.status}/>}<CaseActivity key={'tasks-' + record.reference} reference={record.reference} username={user.username} kinds={['task', 'review_request', 'reopening_request']}/>{user.permissions.includes('complaint_operations') && <Conflicts reference={record.reference} username={user.username}/>}</>}
    {workspaceTab === 'evidence' && <><Evidence key={"evidence-" + record.reference} reference={record.reference} username={user.username}/>{record.can_read_disclosures && <CaseDisclosures reference={record.reference} user={user} canDisclose={record.can_disclose}/>}</>}
    {workspaceTab === 'activity' && <CaseActivity key={record.reference} reference={record.reference} username={user.username}/>}
    {workspaceTab === 'overview' && record.actions.length > 0 && <section className="panel workflow"><h2>Update workflow</h2><form onSubmit={advance}>
      <label>Next status <select name="target" required value={target} onChange={event => setTarget(event.target.value)}><option value="">Select an action</option>{record.actions.map(action => <option key={action} value={action}>{statuses[action]}</option>)}</select></label>
      {target === 'assigned' && <label>Officer <select name="officer" required defaultValue=""><option value="">Select an officer</option>{record.officers.map(officer => <option key={officer.id} value={officer.id}>{officer.username}</option>)}</select></label>}
      <label>Internal workflow note <textarea name="note" maxLength={4000} required={noteRequired}/></label>
      <label>Consumer-visible update <textarea name="public_summary" maxLength={4000}/></label>
      <Failure error={error}/><button disabled={busy || !target}>Save status update</button>
    </form></section>}
  </section>;
}

function App() {
  const { pathname } = useLocation();
  const navigate = useNavigate();
  const [signOutError, setSignOutError] = useState<unknown>(null);
  const [sidebarOpen, setSidebarOpen] = useState(() => localStorage.getItem('icpcms-sidebar') === 'open');
  const [collapsedGroups, setCollapsedGroups] = useState<string[]>(() => {
    try { return JSON.parse(localStorage.getItem('icpcms-sidebar-groups') ?? '[]'); } catch { return []; }
  });
  const session = useQuery({ queryKey: sessionKey, queryFn: () => api<{user: User | null}>('session/'), staleTime: 60000 });
  const user = session.data?.user ?? null;
  const available = user ? workspaceModules(user.roles, user.permissions) : [];
  const noticeSummary = useQuery({
    queryKey: ['notice-summary', user?.username],
    queryFn: () => api<{unread: number}>('notices/summary/', undefined),
    enabled: Boolean(user),
    refetchInterval: 60_000,
  });
  const queueSummary = useQuery({
    queryKey: ['queue-summary', user?.username],
    queryFn: () => api<{messages: number; tasks: number; appointments: number; outcomes: number}>('queues/summary/', undefined),
    enabled: Boolean(user),
    refetchInterval: 60_000,
  });
  const navigationGroups = available.reduce<Record<string, typeof available>>((groups, item) => {
    (groups[item.group] ??= []).push(item);
    return groups;
  }, {});
  const closeSidebarOnPhone = () => {
    if (window.matchMedia('(max-width: 760px)').matches) setSidebarOpen(false);
  };
  const current = workspacePath(pathname);
  const accountPath = current === '/profile';
  const showWorkspace = Boolean(user && (accountPath || available.some(item => item.path === current)));
  useEffect(() => { localStorage.setItem('icpcms-sidebar', sidebarOpen ? 'open' : 'closed'); }, [sidebarOpen]);
  useEffect(() => { localStorage.setItem('icpcms-sidebar-groups', JSON.stringify(collapsedGroups)); }, [collapsedGroups]);
  useEffect(() => {
    if (!user) return;
    let ended = false;
    let idleTimer: number | undefined;
    const endSession = () => {
      if (ended) return;
      ended = true;
      const csrf = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)?.[1] ?? '';
      fetch('/api/v1/logout/', { method: 'POST', credentials: 'same-origin', keepalive: true,
        headers: {'Content-Type': 'application/json', 'X-CSRFToken': decodeURIComponent(csrf)}, body: '{}' }).catch(() => undefined);
      window.location.replace('/login');
    };
    const resetIdleTimer = () => {
      if (idleTimer !== undefined) window.clearTimeout(idleTimer);
      idleTimer = window.setTimeout(endSession, 15 * 60 * 1000);
    };
    const activityEvents = ['pointerdown', 'keydown', 'scroll', 'touchstart'] as const;
    activityEvents.forEach(eventName => window.addEventListener(eventName, resetIdleTimer, { passive: true }));
    resetIdleTimer();
    return () => {
      if (idleTimer !== undefined) window.clearTimeout(idleTimer);
      activityEvents.forEach(eventName => window.removeEventListener(eventName, resetIdleTimer));
    };
  }, [user]);
  const protect = (render: (actor: User) => ReactNode) => {
    if (!user) return <Navigate to="/login" replace/>;
    if (!accountPath && !available.some(item => item.path === current)) {
      return <section className="panel"><h1>Module unavailable for this account</h1><Link to={workspaceHome(user.roles)}>Return to your workspace</Link></section>;
    }
    return render(user);
  };
  async function signOut() {
    setSignOutError(null);
    try {
      await api('logout/', {});
      window.location.replace('/');
    } catch (error) { setSignOutError(error); }
  }
  return <>
    <a className="skip" href="#main">Skip to content</a>
    <header><Link className="brand" to="/" onDoubleClick={event => { event.preventDefault(); navigate('/administrator-access'); }} title="ICPCMS"><span><Scale size={23}/></span><span>ICPCMS<small>Consumer complaints</small></span></Link>
      <nav aria-label="Main navigation">{user && showWorkspace && <button className="workspace-toggle" type="button" onClick={() => setSidebarOpen(open => !open)} aria-label={sidebarOpen ? 'Close workspace menu' : 'Open workspace menu'} aria-expanded={sidebarOpen} aria-controls="workspace-sidebar">{sidebarOpen ? <PanelLeftClose size={19}/> : <Menu size={19}/>}<span>Workspace</span></button>}<Link to="/resources">Resources</Link><Link to="/recall-alerts">Recall alerts</Link>{user ? (!showWorkspace && <Link to={workspaceHome(user.roles)}>My workspace</Link>) : <><Link to="/login">Sign in</Link><Link className="button" to="/register">Create account</Link></>}</nav>
    </header>
    {showWorkspace && sidebarOpen && <button className="sidebar-scrim" type="button" aria-label="Close workspace menu" onClick={() => setSidebarOpen(false)}/>}
    <div className={showWorkspace ? `module-layout ${sidebarOpen ? 'sidebar-open' : 'sidebar-closed'}` : undefined}>
    {showWorkspace && user && <aside className="module-sidebar" id="workspace-sidebar">
      <div className="sidebar-head"><div className="sidebar-identity"><Scale size={20}/><span><span className="sidebar-kicker">ICPCMS workspace</span><p>{workspaceTitle(user.roles)}</p></span></div><button type="button" className="sidebar-close" onClick={() => setSidebarOpen(false)} aria-label="Close workspace menu"><X size={19}/></button></div>
      <nav aria-label="Workspace modules">
        {Object.entries(navigationGroups).map(([group, items]) => <section className={`sidebar-group ${collapsedGroups.includes(group) ? 'is-collapsed' : ''}`} key={group}><button type="button" className="sidebar-group-toggle" onClick={() => setCollapsedGroups(current => current.includes(group) ? current.filter(value => value !== group) : [...current, group])} aria-expanded={!collapsedGroups.includes(group)}><span>{group}</span><ChevronDown size={15}/></button>{items.map((item, index) => { const Icon = moduleIcons[item.path] ?? FolderOpen;
          const count = item.path === '/notifications' ? noticeSummary.data?.unread : item.path === '/messages' ? queueSummary.data?.messages : item.path === '/appointments' ? queueSummary.data?.appointments : item.path === '/tasks' ? queueSummary.data?.tasks : item.path === '/outcomes' ? queueSummary.data?.outcomes : 0;
          return <NavLink key={item.path + index} to={item.path} end onClick={closeSidebarOnPhone} title={item.label}><Icon size={17}/><span className="nav-label">{item.label}</span>{count ? <span className="nav-counter" aria-label={`${count} outstanding`}>{count > 99 ? '99+' : count}</span> : null}</NavLink>; })}</section>)}
      </nav>
      <div className="sidebar-footer">
        <Link className="sidebar-profile" to="/profile" onClick={closeSidebarOnPhone}><span className="profile-initial">{user.username.slice(0, 1).toUpperCase()}</span><span><strong>{user.username}</strong><small>{workspaceTitle(user.roles)}</small></span></Link>
        <Link to="/profile" onClick={closeSidebarOnPhone}><UserRound size={17}/><span className="sidebar-action-label">My account</span></Link>
        <button type="button" onClick={signOut}><LogOut size={17}/><span className="sidebar-action-label">Sign out</span></button>
      </div>
    </aside>}
    <main id="main">
      <Failure error={signOutError}/>
      {showWorkspace && current !== '/dashboard' && <Link className="back-dashboard" to="/dashboard">Back to dashboard</Link>}
      {session.isPending ? <p role="status">Loading workspace…</p> : session.isError ? <Failure error={session.error}/> :
      <Routes>
        <Route path="/" element={user ? <Navigate to={workspaceHome(user.roles)} replace/> : <Landing user={null}/>}/>
        <Route path="/dashboard" element={protect(actor => <Dashboard user={actor}/>)}/>
        <Route path="/login" element={user ? <Navigate to={workspaceHome(user.roles)} replace/> : <Account key="login"/>}/>
        <Route path="/administrator-login" element={user ? <Navigate to={workspaceHome(user.roles)} replace/> : <Account key="administrator-login" administrator/>}/>
        <Route path="/register" element={user ? <Navigate to={workspaceHome(user.roles)} replace/> : <Account key="register" registration/>}/>
        <Route path="/verify" element={<AccountRecovery key="verify" mode="verify"/>}/>
        <Route path="/reset" element={<AccountRecovery key="reset" mode="reset"/>}/>
        <Route path="/recovery-email" element={<AccountRecovery key="recovery-email" mode="recovery-email"/>}/>
        <Route path="/verification-email" element={<AccountRecovery key="verification-email" mode="verification-email"/>}/>
        <Route path="/setup-super-admin" element={user ? <Navigate to={workspaceHome(user.roles)} replace/> : <InitialAdmin/>}/>
        <Route path="/administrator-access" element={user ? <Navigate to={workspaceHome(user.roles)} replace/> : <AdministratorAccess/>}/>
        <Route path="/resources" element={<Resources/>}/>
        <Route path="/resources/:language/:id" element={<ResourceArticle/>}/>
        <Route path="/escalations" element={protect(actor => <Escalations username={actor.username}/>)}/>
        <Route path="/reports" element={protect(actor => <Operations username={actor.username}/>)}/>
        <Route path="/consumer-feedback" element={protect(actor => actor.permissions.includes('reporting') ? <ConsumerFeedback username={actor.username}/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/editorial" element={protect(actor => <Editorial username={actor.username}/>)}/>
        <Route path="/organisations" element={protect(actor => <OrganisationManager username={actor.username}/>)}/>
        <Route path="/committees" element={protect(actor => actor.permissions.includes('complaint_operations') ? <Committees username={actor.username}/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/supplier" element={<Navigate to="/organisations" replace/>}/>
        <Route path="/stakeholders" element={<Navigate to="/organisations" replace/>}/>
        <Route path="/administration" element={protect(actor => <Administration key={actor.username} user={actor}/>)}/>
        <Route path="/recall-alerts" element={<Recalls key="public"/>}/>
        <Route path="/recalls" element={protect(actor => <Recalls key={actor.username} user={actor}/>)}/>
        <Route path="/profile" element={protect(actor => <AccountProfile username={actor.username}/>)}/>
        <Route path="/assisted-intake" element={protect(actor => actor.roles.includes("administrator") ? <AssistedIntake/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/consumer-registry" element={protect(actor => actor.permissions.includes('registry') ? <ConsumerRegistry username={actor.username}/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/consumer-registry/:id" element={protect(actor => actor.permissions.includes('registry') ? <ConsumerRecord username={actor.username}/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/legal-templates" element={protect(actor => actor.roles.includes("administrator") ? <NoticeTemplates username={actor.username}/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/notifications" element={protect(actor => <Notices username={actor.username}/>)}/>
        <Route path="/messages" element={protect(actor => <WorkQueue queue="messages" username={actor.username} administrator={actor.roles.includes('administrator')}/>)}/>
        <Route path="/appointments" element={protect(actor => <Appointments user={actor}/>)}/>
        <Route path="/outcomes" element={protect(actor => <WorkQueue queue="outcomes" username={actor.username}/>)}/>
        <Route path="/tasks" element={protect(actor => actor.roles.includes('administrator') ? <WorkQueue queue="tasks" username={actor.username} administrator/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/approvals" element={protect(actor => actor.permissions.includes('complaint_operations') ? <ApprovalsInbox username={actor.username}/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/complaints" element={protect(actor => <Dashboard user={actor} management/> )}/>
        <Route path="/track" element={protect(actor => actor.roles.includes('consumer') ? <TrackComplaint user={actor}/> : <Navigate to="/dashboard" replace/>)}/>
        <Route path="/complaints/new" element={protect(actor => actor.roles.includes('consumer') ? <ComplaintWizard username={actor.username}/> : <Navigate to="/complaints" replace/>)}/>
        <Route path="/complaints/:reference" element={protect(actor => <ComplaintDetail user={actor}/>)}/>
        <Route path="*" element={<section className="panel"><h1>Page unavailable</h1><Link to="/">Return home</Link></section>}/>
      </Routes>}
    </main>
    </div>
    <footer><strong>ICPCMS</strong><span>Proposed by Mornipac Consultants · Development workspace</span></footer>
  </>;
}

createRoot(document.getElementById('root')!).render(<QueryClientProvider client={new QueryClient()}><BrowserRouter><App/></BrowserRouter></QueryClientProvider>);
