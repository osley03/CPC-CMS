import { useState, type FormEvent, type ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';
import type { User } from './api';
import { StakeholderImport } from './StakeholderImport';
import { Mediation } from './Mediation';

type Page<T> = {results: T[]; next: string | null; previous: string | null};
type Organisation = {id: number; name: string; kind: string; registry_number: string; industry: string};
type Disclosure = {id: number; supplier_name: string; summary: string; deadline: string};
type Reply = {id: number; kind: string; body: string};
type RecordEntry = {id: number; external_reference: string; supplier: string; province: string; category: string; description: string; status: string; response: string};
const provinces = {
  harare: 'Harare', bulawayo: 'Bulawayo', manicaland: 'Manicaland', masvingo: 'Masvingo', midlands: 'Midlands',
  'mash-central': 'Mashonaland Central', 'mash-east': 'Mashonaland East', 'mash-west': 'Mashonaland West',
  'mat-north': 'Matabeleland North', 'mat-south': 'Matabeleland South',
};
const replyLabels: Record<string, string> = {response: 'Response', settlement: 'Settlement proposal', corrective_action: 'Corrective action'};

function Records<T>({ endpoint, username, empty, children }: {
  endpoint: string; username: string; empty: string; children: (items: T[]) => ReactNode;
}) {
  const [page, setPage] = useState(1);
  const records = useQuery({queryKey: ['partners', username, endpoint, page], queryFn: () => api<Page<T>>(endpoint + '?page=' + page)});
  return <>
    {records.isPending && <p role="status">Loading records…</p>}
    {records.error && <p className="error" role="alert">{records.error.message}</p>}
    {records.data && <>
      {records.data.results.length ? children(records.data.results) : <p>{empty}</p>}
      {(page > 1 || records.data.next) && <div className="pagination">
        <button disabled={!records.data.previous} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page}</span><button disabled={!records.data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div>}
    </>}
  </>;
}

function RecordForm({ username, endpoint, label, children }: {username: string; endpoint: string; label: string; children: ReactNode}) {
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setSaved(false);
    setBusy(true);
    setError('');
    try {
      await api(endpoint, Object.fromEntries(new FormData(form)));
      form.reset();
      setSaved(true);
      await client.invalidateQueries({queryKey: ['partners', username]});
    } catch (err) {setError(err instanceof Error ? err.message : 'Unable to save the record.');}
    finally {setBusy(false);}
  }
  return <form className="workflow" onSubmit={save}>
    {children}
    {error && <p role="alert" className="error">{error}</p>}
    {saved && <p role="status">Saved.</p>}
    <button disabled={busy}>{label}</button>
  </form>;
}

export function OrganisationManager({username}: {username: string}) {
  return <section className="panel">
    <h1>Verified organisations</h1>
    <RecordForm username={username} endpoint="organisations/" label="Register verified organisation">
      <label>Name <input name="name" required maxLength={200}/></label>
      <label>Type <select name="kind"><option value="supplier">Supplier</option><option value="stakeholder">Stakeholder</option></select></label>
      <label>Registry number <input name="registry_number" required maxLength={100}/></label>
      <label>Industry <input name="industry" maxLength={100}/></label>
    </RecordForm>
    <div className="workflow"><Records<Organisation> endpoint="organisations/" username={username} empty="No organisations are registered.">
      {items => <ul className="case-entries">{items.map(item => <li key={item.id}>
        <h3>{item.name}</h3><p>{item.kind} · {item.registry_number}</p>
        <details><summary>Approve account membership</summary>
          <RecordForm username={username} endpoint={'organisations/' + item.id + '/approve/'} label="Approve membership">
            <label>Verified representative email <input name="email" type="email" required maxLength={150}/></label>
          </RecordForm>
        </details>
      </li>)}</ul>}
    </Records></div>
  </section>;
}

function Responses({username, endpoint, canReply}: {username: string; endpoint: string; canReply: boolean}) {
  return <details className="workflow">
    <summary>Responses and proposals</summary>
    <Records<Reply> username={username} endpoint={endpoint} empty="No responses have been recorded.">
      {items => <ul className="case-entries">{items.map(item => <li key={item.id}><strong>{replyLabels[item.kind]}</strong><p>{item.body}</p></li>)}</ul>}
    </Records>
    {canReply && <RecordForm username={username} endpoint={endpoint} label="Send response">
      <label>Type <select name="kind">{Object.entries(replyLabels).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>Details <textarea name="body" required maxLength={12000}/></label>
    </RecordForm>}
  </details>;
}

function Disclosures({username, endpoint, canReply}: {username: string; endpoint: string; canReply: boolean}) {
  return <Records<Disclosure> endpoint={endpoint} username={username} empty="No complaints have been formally disclosed.">
    {items => <ul className="case-entries">{items.map(item => <li key={item.id}>
      <h3>{item.supplier_name}</h3><p>Reply by {item.deadline}</p><p>{item.summary}</p>
      <Responses username={username} endpoint={endpoint + item.id + '/responses/'} canReply={canReply}/>
      {canReply && <Mediation endpoint={endpoint + item.id + "/mediation/"} username={username}/>}
    </li>)}</ul>}
  </Records>;
}

export function SupplierPortal({username}: {username: string}) {
  return <section className="panel">
    <h1>Supplier disclosures</h1>
    <Disclosures username={username} endpoint="supplier-disclosures/" canReply/>
  </section>;
}

export function CaseDisclosures({reference, user, canDisclose}: {reference: string; user: User; canDisclose: boolean}) {
  const endpoint = 'complaints/' + reference + '/disclosures/';
  return <section className="panel workflow">
    <h2>Supplier disclosures</h2>
    <Disclosures username={user.username} endpoint={endpoint} canReply={false}/>
    {canDisclose && <Records<Organisation> endpoint="organisations/" username={user.username} empty="No verified suppliers are registered.">
      {items => <RecordForm username={user.username} endpoint={endpoint} label="Disclose to supplier">
        <label>Supplier <select name="supplier" required>{items.filter(item => item.kind === 'supplier').map(item => <option value={item.id} key={item.id}>{item.name}</option>)}</select></label>
        <label>Response deadline <input type="date" name="deadline" required/></label>
        <label>Supplier-visible summary <textarea name="summary" required maxLength={12000}/></label>
      </RecordForm>}
    </Records>}
  </section>;
}

export function Stakeholders({user}: {user: User}) {
  const canSubmit = user.roles.includes('stakeholder');
  const canReview = user.roles.some(role => role === 'intake' || role === 'supervisor');
  return <section className="panel">
    <h1>Stakeholder records</h1>
    <Records<RecordEntry> endpoint="stakeholder-records/" username={user.username} empty="No stakeholder records are available.">
      {items => <ul className="case-entries">{items.map(item => <li key={item.id}>
        <span className="status">{item.status}</span><h3>{item.external_reference}</h3>
        <p>{item.supplier} · {item.category} · {item.province}</p><p>{item.description}</p>
        {item.response && <p>{item.response}</p>}
        {canReview && item.status === 'pending' && <RecordForm username={user.username} endpoint={'stakeholder-records/' + item.id + '/review/'} label="Record decision">
          <label>Decision <select name="status"><option value="accepted">Accept</option><option value="rejected">Reject</option></select></label>
          <label>Reason <textarea name="response" required maxLength={4000}/></label>
        </RecordForm>}
      </li>)}</ul>}
    </Records>
    {canSubmit && <Records<Organisation> endpoint="organisations/" username={user.username} empty="Your organisation membership must be approved before you can submit records.">
      {items => <><StakeholderImport organisations={items} username={user.username}/>
      <RecordForm username={user.username} endpoint="stakeholder-records/" label="Submit record">
        <h2>New stakeholder record</h2>
        <label>Organisation <select name="organisation" required>{items.filter(item => item.kind === 'stakeholder').map(item => <option key={item.id} value={item.id}>{item.name}</option>)}</select></label>
        <label>Province <select name="province">{Object.entries(provinces).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label>External reference <input name="external_reference" required maxLength={120}/></label>
        <label>Category <input name="category" required maxLength={100}/></label>
        <label>Supplier <input name="supplier" required maxLength={180}/></label>
        <label>Complaint summary <textarea name="description" required maxLength={12000}/></label>
      </RecordForm></>}
    </Records>}
  </section>;
}
