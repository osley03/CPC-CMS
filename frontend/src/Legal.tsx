import { useState, type FormEvent, type ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Result<T> = {results: T[]; next: string | null; previous: string | null; can_write?: boolean; can_draft?: boolean; can_approve?: boolean};
type Template = {id: number; name: string; version: number; preamble: string};
type RecordEntry = {id: number; kind: string; subject: string; details: string; provisions: string; destination: string; deadline: string | null};
type Notice = {id: number; subject: string; recipient: string; status: string; body: string; template_name: string; template_version: number};
const recordKinds: Record<string, string> = {assessment: 'Legal assessment', correspondence: 'Legal correspondence',
  court: 'Court referral', regulator: 'Regulatory referral', outcome: 'Legal outcome'};

function Form({endpoint, label, children}: {endpoint: string; label: string; children: ReactNode}) {
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [saved, setSaved] = useState(false);
  const client = useQueryClient();
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values: Record<string, unknown> = Object.fromEntries(new FormData(form));
    if (values.deadline === '') values.deadline = null;
    setBusy(true); setError(''); setSaved(false);
    try {
      await api(endpoint, values);
      form.reset(); setSaved(true);
      await client.invalidateQueries({queryKey: ['legal']});
    } catch (err) {setError(err instanceof Error ? err.message : 'The record could not be saved.');}
    finally {setBusy(false);}
  }
  return <form className="workflow" onSubmit={submit}>
    {children}{error && <p role="alert" className="error">{error}</p>}{saved && <p role="status">Saved.</p>}
    <button disabled={busy}>{label}</button>
  </form>;
}

function Data<T>({endpoint, username, children}: {endpoint: string; username: string; children: (data: Result<T>) => ReactNode}) {
  const [page, setPage] = useState(1);
  const query = useQuery({queryKey: ['legal', username, endpoint, page], queryFn: () => api<Result<T>>(endpoint + '?page=' + page)});
  const data = query.data;
  return <>
    {query.isPending && <p role="status">Loading legal records…</p>}
    {query.error && <p role="alert" className="error">{query.error.message}</p>}
    {data && <>
      {children(data)}
      {(page > 1 || data.next) && <div className="pagination">
        <button disabled={!data.previous} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page}</span>
        <button disabled={!data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div>}
    </>}
  </>;
}

export function NoticeTemplates({username}: {username: string}) {
  return <section className="panel">
    <h1>Approved legal notice templates</h1>
    <Data<Template> endpoint="legal-templates/" username={username}>{data =>
      data.results.length ? <ul className="case-entries">{data.results.map(t => <li key={t.id}><h3>{t.name} · Version {t.version}</h3></li>)}</ul> : <p>No templates have been registered.</p>
    }</Data>
    <Form endpoint="legal-templates/" label="Register approved template">
      <label>Template name <input name="name" maxLength={160} required/></label>
      <label>Version <input name="version" type="number" min={1} max={32767} required/></label>
      <label>Approved preamble <textarea name="preamble" rows={5} maxLength={16000} required/></label>
    </Form>
  </section>;
}

export function CaseLegal({reference, username}: {reference: string; username: string}) {
  const [open, setOpen] = useState(false);
  const base = 'complaints/' + reference + '/';
  return <details className="panel workflow" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Confidential legal workspace</summary>
    {open && <>
      <h2>Legal records</h2>
      <Data<RecordEntry> endpoint={base + 'legal-records/'} username={username}>{data => <>
        {data.results.length ? <ul className="case-entries">{data.results.map(item => <li key={item.id}>
          <span className="status">{recordKinds[item.kind]}</span><h3>{item.subject}</h3><p>{item.details}</p>
          {item.provisions && <p>Provisions {item.provisions}</p>}{item.destination && <p>Destination {item.destination}</p>}
          {item.deadline && <p>Deadline {item.deadline}</p>}
        </li>)}</ul> : <p>No legal records have been added.</p>}
        {data.can_write && <Form endpoint={base + 'legal-records/'} label="Record legal activity">
          <label>Activity <select name="kind">{Object.entries(recordKinds).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
          <label>Subject <input name="subject" maxLength={180} required/></label>
          <label>Details <textarea name="details" maxLength={12000} rows={4} required/></label>
          <label>Applicable provisions <input name="provisions" maxLength={500}/></label>
          <label>Referral destination <input name="destination" maxLength={180}/></label>
          <label>Deadline <input name="deadline" type="date"/></label>
        </Form>}
      </>}</Data>
      <h2 className="workflow">Legal notices</h2>
      <Data<Notice> endpoint={base + 'legal-notices/'} username={username}>{data => <>
        {data.results.length ? <ul className="case-entries">{data.results.map(item => <li key={item.id}>
          <span className="status">{item.status}</span><h3>{item.subject}</h3>
          <p>{item.recipient} · {item.template_name} v{item.template_version}</p><p>{item.body}</p>
          {['approved', 'issued'].includes(item.status) && <a href={'/api/v1/' + base + 'legal-notices/' + item.id + '/download/'} download>Download approved notice</a>}
          {(item.status === 'drafted' && data.can_approve || item.status === 'approved' && data.can_draft) &&
            <Form endpoint={base + 'legal-notices/' + item.id + '/decision/'} label="Record notice decision">
              <label>Decision <select name="operation">{item.status === 'drafted' ?
                <><option value="approve">Approve</option><option value="reject">Reject</option></> : <option value="issue">Record issuance</option>}</select></label>
              <label>Reason or issuance record <textarea name="reason" maxLength={4000} required/></label>
            </Form>}
        </li>)}</ul> : <p>No notices have been drafted.</p>}
        {data.can_draft && <Data<Template> endpoint="legal-templates/" username={username}>{templates =>
          templates.results.length ? <Form endpoint={base + 'legal-notices/'} label="Submit notice for approval">
            <label>Approved template <select name="template">{templates.results.map(t => <option key={t.id} value={t.id}>{t.name} v{t.version}</option>)}</select></label>
            <label>Recipient <input name="recipient" maxLength={220} required/></label>
            <label>Subject <input name="subject" maxLength={180} required/></label>
            <label>Notice body <textarea name="body" maxLength={12000} rows={7} required/></label>
          </Form> : <p>An approved template is required before a notice can be drafted.</p>
        }</Data>}
      </>}</Data>
    </>}
  </details>;
}
