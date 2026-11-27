import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Control = {
  next: string | null; previous: string | null; supervisor: boolean; targets: string[];
  candidates: {role: string; user_id: number; user__username: string}[];
  results: {operation: string; reason: string; created_at: string}[];
};

const operations: Record<string, string> = {reopen: 'Reopen case', reassign: 'Reassign officer', specialist: 'Assign specialist', transfer: 'Transfer province'};
const roles: Record<string, string> = {investigator: 'Investigation officer', mediator: 'Mediation officer', legal: 'Legal officer'};

export function CaseControl({reference, username, status}: {reference: string; username: string; status: string}) {
  const [page, setPage] = useState(1);
  const [operation, setOperation] = useState('');
  const [role, setRole] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const key = ['case-control', username, reference];
  const path = 'complaints/' + reference + '/case-control/';
  const control = useQuery({queryKey: [...key, page], queryFn: () => api<Control>(path + '?page=' + page)});
  const closed = ['closed', 'rejected'].includes(status);
  const actions = control.data?.supervisor ? (closed ? ['reopen'] : ['reassign', 'specialist']) : [];
  if (['submitted', 'accepted', 'assigned', 'investigating'].includes(status) && control.data?.targets.length) actions.push('transfer');
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError('');
    try {
      await api(path, Object.fromEntries(new FormData(form)));
      form.reset();
      setOperation('');
      setPage(1);
      await client.invalidateQueries({queryKey: ['complaint', username, reference]});
      await Promise.all(['complaints', 'metrics', 'case-control', 'activity'].map(query => client.invalidateQueries({queryKey: [query]})));
    } catch (err) {setError(err instanceof Error ? err.message : 'Unable to apply the change.');}
    finally {setBusy(false);}
  }

  return <section className="panel workflow">
    <h2>Case management</h2>
    {control.isPending && <p role="status">Loading case management history…</p>}
    {(error || control.error) && <p role="alert" className="error">{error || control.error?.message}</p>}
    {control.data && <>
      {control.data.results.length ? <ul className="case-entries">{control.data.results.map((row, index) => <li key={index}>
        <strong>{operations[row.operation]}</strong><p>{row.reason}</p><small>{new Date(row.created_at).toLocaleDateString('en-GB')}</small>
      </li>)}</ul> : <p>No case management actions have been recorded.</p>}
      {(page > 1 || control.data.next) && <div className="pagination">
        <button disabled={!control.data.previous} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page}</span>
        <button disabled={!control.data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div>}
      {actions.length > 0 && <form onSubmit={save}>
        <label>Action <select name="operation" value={operation} onChange={e => {setOperation(e.target.value); setRole('');}} required>
          <option value="">Select an action</option>{actions.map(item => <option value={item} key={item}>{operations[item]}</option>)}
        </select></label>
        {operation === 'specialist' && <label>Role <select name="role" value={role} onChange={e => setRole(e.target.value)} required>
          <option value="">Choose a role</option>{Object.entries(roles).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select></label>}
        {(operation === 'reassign' || (operation === 'specialist' && role)) && <label>Officer <select name="officer" key={role} required>
          <option value="">Choose an officer</option>{control.data.candidates.filter(item => item.role === (operation === 'reassign' ? 'officer' : role))
            .map(item => <option key={item.user_id} value={item.user_id}>{item.user__username}</option>)}
        </select></label>}
        {operation === 'transfer' && <label>Destination province <select name="province" required>
          <option value="">Choose a province</option>{control.data.targets.map(item => <option key={item} value={item}>{item}</option>)}
        </select></label>}
        {operation && <><label>Reason <textarea name="reason" required maxLength={4000}/></label><button disabled={busy}>Apply change</button></>}
      </form>}
    </>}
  </section>;
}
