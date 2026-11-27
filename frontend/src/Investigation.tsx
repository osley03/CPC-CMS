import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

const labels: Record<string, string> = {
  plan: 'Record investigation plan', inspection: 'Record inspection', interview: 'Record interview',
  submit: 'Submit findings', approve: 'Approve findings', return: 'Return for further work',
};
type Data = {
  state: string | null; plan: string; findings: string; actions: string[];
  events: {id: number; operation: string; text: string; created_at: string}[];
};

export function Investigation({reference, username, status}: {reference: string; username: string; status: string}) {
  const [open, setOpen] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const client = useQueryClient();
  const key = ['investigation', username, reference];
  const endpoint = 'complaints/' + reference + '/investigation/';
  const query = useQuery({queryKey: [...key, status], queryFn: () => api<Data>(endpoint), enabled: open});
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setError('');
    setBusy(true);
    try {
      await api(endpoint, Object.fromEntries(new FormData(form)));
      form.reset();
      await client.invalidateQueries({queryKey: key});
    } catch (err) { setError(err instanceof Error ? err.message : 'Investigation could not be saved.'); }
    finally { setBusy(false); }
  }
  const data = query.data;
  return <details className="panel workflow" onToggle={event => setOpen(event.currentTarget.open)}>
    <summary>Investigation records</summary>
    {open && query.isPending && <p role="status">Loading investigation…</p>}
    {(query.error || error) && <p role="alert" className="error">{query.error?.message || error}</p>}
    {data && <>
      {data.state ? <p className="status">{data.state}</p> : <p>No investigation plan has been recorded.</p>}
      <ul className="case-entries">{data.events.map(event => <li key={event.id}>
        <strong>{labels[event.operation]}</strong>
        <p>{event.text}</p>
        <small>{new Date(event.created_at).toLocaleDateString('en-ZW', {timeZone: 'Africa/Harare'})}</small>
      </li>)}</ul>
      {!!data.actions.length && <form className="workflow" onSubmit={save}>
        <label>Investigation action <select name="operation">{data.actions.map(action =>
          <option key={action} value={action}>{labels[action]}</option>)}</select></label>
        <label>Investigation details <textarea name="text" maxLength={12000} required/></label>
        <button disabled={busy}>Save investigation action</button>
      </form>}
    </>}
  </details>;
}
