import { useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, type User } from './api';

type Config = {id: number; name: string; active: boolean; province?: string; guidance?: string; priority?: string; suggested_days?: number | null; department?: number | null; address?: string; district?: number};
type Account = {id: number; username: string; is_active: boolean; roles: {role: string; province: string}[]; permissions: string[]};
type Audit = {id: number; actor: string; action: string; target: string; changes: Record<string, unknown>; created_at: string};
type Page<T> = {results: T[]; next: string | null; previous: string | null};
const sections = {categories: 'Complaint categories', departments: 'Departments', districts: 'Districts', offices: 'Regional offices', accounts: 'User accounts', audit: 'Administrative audit', health: 'System health'};
type Section = keyof typeof sections;
const provinces = {
  harare: 'Harare', bulawayo: 'Bulawayo', manicaland: 'Manicaland', masvingo: 'Masvingo',
  midlands: 'Midlands', 'mash-central': 'Mashonaland Central', 'mash-east': 'Mashonaland East',
  'mash-west': 'Mashonaland West', 'mat-north': 'Matabeleland North', 'mat-south': 'Matabeleland South',
};
const assignableRoles = [['consumer', 'Consumer']] as const;
const administratorCapabilities = [
  ['complaint_operations', 'Complaint operations'], ['investigation', 'Investigation'], ['mediation', 'Mediation'], ['legal', 'Legal assessment'], ['compliance', 'Compliance verification'],
  ['reporting', 'Reporting'], ['registry', 'Supplier registry'], ['content', 'Public content'], ['configuration', 'System configuration'], ['audit', 'Audit access'],
] as const;

function AccountAccess({ account, save, busy }: {account: Account; save: (endpoint: string, values: Record<string, unknown>, method: 'POST' | 'PATCH') => Promise<boolean>; busy: boolean}) {
  const current = account.roles[0];
  const [role, setRole] = useState('consumer');
  return <details>
    <summary>Assign workspace role</summary>
    <form onSubmit={async event => {
      event.preventDefault();
      await save('settings/accounts/' + account.id + '/access/', {role}, 'POST');
    }}>
      <label>Role <select value={role} onChange={event => setRole(event.target.value)}>
        {assignableRoles.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>
      <p className="hint">Administrator accounts can only be created through protected Administrator setup, which enrols an authenticator before private access is permitted.</p>
      <button disabled={busy}>Save account access</button>
    </form>
  </details>;
}

function AdministratorPermissions({account, save, busy}: {account: Account; save: (endpoint: string, values: Record<string, unknown>, method: 'POST' | 'PATCH') => Promise<boolean>; busy: boolean}) {
  return <details><summary>Administrator permissions</summary><form onSubmit={async event => {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    await save('settings/accounts/' + account.id + '/permissions/', {permissions: form.getAll('permissions')}, 'POST');
  }}><p className="hint">Permissions take effect on the administrator’s next request. Keep at least one account with configuration access.</p>
    {administratorCapabilities.map(([value, label]) => <label key={value}>{label}<input name="permissions" type="checkbox" value={value} defaultChecked={account.permissions.includes(value)}/></label>)}
    <button disabled={busy}>Save administrator permissions</button>
  </form></details>;
}

function SettingsPanel({user, section}: {user: User; section: Section}) {
  const [page, setPage] = useState(1);
  const [auditSearch, setAuditSearch] = useState('');
  const [editing, setEditing] = useState<Config | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const key = ['settings', user.username];
  const path = 'settings/' + section + '/';
  const records = useQuery({queryKey: [...key, section, page, auditSearch], queryFn: () => api<Page<Config | Account | Audit>>(path + '?page=' + page + (section === 'audit' && auditSearch ? '&search=' + encodeURIComponent(auditSearch) : ''))});
  const districts = useQuery({queryKey: [...key, 'districts', 1], queryFn: () => api<Page<Config>>('settings/districts/'), enabled: section === 'offices'});
  const departments = useQuery({queryKey: [...key, 'departments', 1], queryFn: () => api<Page<Config>>('settings/departments/'), enabled: section === 'categories'});
  const editingSettings = section !== 'accounts' && section !== 'audit';

  async function save(endpoint: string, values: Record<string, unknown>, method: 'POST' | 'PATCH') {
    setBusy(true);
    setError('');
    try {
      await api(endpoint, values, method);
      await Promise.all([client.invalidateQueries({queryKey: key}), client.invalidateQueries({queryKey: ['categories']})]);
      return true;
    } catch (err) {setError(err instanceof Error ? err.message : 'The change could not be saved.'); return false;}
    finally {setBusy(false);}
  }
  const data = records.data;
  return <>
    {(records.error || error) && <p role="alert" className="error">{records.error?.message || error}</p>}
    {records.isPending && <p role="status">Loading records…</p>}
    {section === 'audit' && <form className="filters" onSubmit={event => { event.preventDefault(); setAuditSearch(String(new FormData(event.currentTarget).get('search') ?? '')); setPage(1); }}><label>Search audit history <input name="search" defaultValue={auditSearch} placeholder="Action or target"/></label><button>Search</button></form>}
    {data && <>
      {data.results.length ? <ul className="case-entries">{data.results.map(row => <li key={row.id}>
        {'name' in row && <><strong>{row.name}</strong><p>{row.active ? 'Active' : 'Inactive'}{row.province && ' · ' + row.province}</p>
          <button type="button" onClick={() => setEditing(row)}>Edit {row.name}</button></>}
        {'username' in row && <><strong>{row.username}</strong><p>{row.is_active ? 'Active' : 'Suspended'} · {row.roles.map(item => [item.role, item.province].filter(Boolean).join(' / ')).join(', ')}</p>
          {row.username !== user.username && !row.roles.some(item => item.role === 'administrator') && (
            <AccountAccess account={row} save={save} busy={busy}/>
          )}
          {row.username !== user.username && row.roles.some(item => item.role === 'administrator') && <AdministratorPermissions account={row} save={save} busy={busy}/>}
          {row.username !== user.username && <details><summary>{row.is_active ? 'Suspend account' : 'Reactivate account'}</summary>
            <form onSubmit={async event => {
              event.preventDefault();
              const form = event.currentTarget;
              if (await save(path + row.id + '/activation/', {active: !row.is_active, reason: new FormData(form).get('reason')}, 'POST')) form.reset();
            }}>
              {row.roles.some(item => item.role === 'administrator') && <p className="hint">Suspending an Administrator invalidates their password. If reactivated, they must reset their password before signing in again.</p>}
              <label>Reason <input name="reason" required maxLength={400}/></label>
              <button disabled={busy}>Confirm {row.is_active ? 'suspension' : 'activation'}</button>
            </form>
          </details>}
        </>}
        {'actor' in row && <><strong>{row.action} · {row.target}</strong><p>{row.actor} · {new Date(row.created_at).toLocaleString('en-GB')}</p>{Object.keys(row.changes).length > 0 && <details><summary>Recorded change details</summary><dl>{Object.entries(row.changes).map(([name, value]) => <div key={name}><dt>{name.replaceAll('_', ' ')}</dt><dd>{typeof value === 'string' ? value : JSON.stringify(value)}</dd></div>)}</dl></details>}</>}
      </li>)}</ul> : <p>No records to display.</p>}
      {(page > 1 || data.next) && <div className="pagination"><button disabled={!data.previous} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page}</span><button disabled={!data.next} onClick={() => setPage(page + 1)}>Next</button></div>}
    </>}
    {editingSettings && <form className="workflow" key={editing?.id ?? 'new'} onSubmit={async event => {
      event.preventDefault();
      const form = event.currentTarget;
      const values: Record<string, unknown> = Object.fromEntries(new FormData(form));
      values.active = values.active === 'on';
      for (const field of ['suggested_days', 'department']) if (values[field] === '') values[field] = null;
      if (await save(editing ? path + editing.id + '/' : path, values, editing ? 'PATCH' : 'POST')) {
        form.reset(); setEditing(null);
      }
    }}>
      <h2>{editing ? 'Edit record' : 'Create record'}</h2>
      <label>Name <input name="name" required maxLength={section === 'categories' ? 100 : section === 'districts' ? 120 : 140} defaultValue={editing?.name}/></label>
      {section === 'districts' && <label>Province <select name="province" defaultValue={editing?.province}>
        {Object.entries(provinces).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
      </select></label>}
      {section === 'offices' && <>
        <label>District <select name="district" required defaultValue={editing?.district ?? ''}><option value="">Choose a district</option>
          {districts.data?.results.map(item => <option key={item.id} value={item.id}>{item.name} · {item.province}</option>)}
        </select></label>
        <label>Address <input name="address" maxLength={400} defaultValue={editing?.address}/></label>
      </>}
      {section === 'categories' && <>
        <label>Department <select name="department" defaultValue={editing?.department ?? ''}><option value="">Unassigned</option>
          {departments.data?.results.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
        </select></label>
        <label>Guidance <textarea name="guidance" maxLength={4000} defaultValue={editing?.guidance}/></label>
        <label>Default priority <select name="priority" defaultValue={editing?.priority ?? 'normal'}><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
        <label>Suggested business days <input type="number" name="suggested_days" min={0} max={32767} defaultValue={editing?.suggested_days ?? ''}/></label>
      </>}
      <label>Active <input name="active" type="checkbox" defaultChecked={editing?.active ?? true}/></label>
      <button disabled={busy}>Save record</button>{editing && <button type="button" onClick={() => setEditing(null)}>Cancel editing</button>}
    </form>}
  </>;
}

type Health = {database: {status: string; latency_ms: number | null}; security: {debug: boolean; https_redirect: boolean; totp_configured: boolean; trusted_gateway: boolean}; delivery: {smtp_configured: boolean}; evidence_storage: string};

function SystemHealth() {
  const health = useQuery({queryKey: ['system-health'], queryFn: () => api<Health>('settings/system-health/', undefined), refetchInterval: 60_000});
  const check = (label: string, value: boolean) => <li><strong>{label}</strong><span className={value ? 'health-ok' : 'health-warning'}>{value ? 'Configured' : 'Needs attention'}</span></li>;
  return <section className="workflow">
    <p>Live readiness checks are refreshed every minute. Configuration values and credentials are never displayed here.</p>
    {health.isPending && <p role="status">Checking service health…</p>}
    {health.error && <p role="alert" className="error">{health.error.message}</p>}
    {health.data && <ul className="health-list">
      <li><strong>Database</strong><span className={health.data.database.status === 'healthy' ? 'health-ok' : 'health-warning'}>{health.data.database.status}{health.data.database.latency_ms !== null ? ` · ${health.data.database.latency_ms} ms` : ''}</span></li>
      {check('Production debugging', !health.data.security.debug)}
      {check('HTTPS redirect', health.data.security.https_redirect)}
      {check('Administrator authenticator encryption', health.data.security.totp_configured)}
      {check('Email delivery credentials', health.data.delivery.smtp_configured)}
      <li><strong>Evidence storage</strong><span>{health.data.evidence_storage}</span></li>
    </ul>}
  </section>;
}

export function Administration({user}: {user: User}) {
  const isAdmin = user.roles.includes('administrator');
  const allowed = (Object.keys(sections) as Section[]).filter(section => {
    if (section === 'accounts' || section === 'audit') return isAdmin;
    return isAdmin;
  });
  const [section, setSection] = useState<Section | undefined>(allowed[0]);
  return <section className="panel">
    <h1>System administration</h1>
    {section ? <>
      <label>Manage <select value={section} onChange={event => setSection(event.target.value as Section)}>
        {allowed.map(item => <option key={item} value={item}>{sections[item]}</option>)}
      </select></label>
      <h2 className="workflow">{sections[section]}</h2>
      {section === 'health' ? <SystemHealth/> : <SettingsPanel key={section} section={section} user={user}/>}
    </> : <p>This workspace requires an administrative or audit role.</p>}
  </section>;
}
