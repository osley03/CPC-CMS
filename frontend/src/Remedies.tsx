import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Remedy = {id: number; description: string; kind: string; amount: string | null; currency: string; deadline: string; state: string};
type Page = {results: Remedy[]; next: string | null; previous: string | null; can_propose: boolean; can_assess: boolean};
const outcomes = {partial: 'Partially verified', noncompliant: 'Non-compliant', verified: 'Verified'};
const kinds = {refund: 'Refund', compensation: 'Compensation', repair: 'Repair', replacement: 'Replacement', corrective: 'Corrective action', other: 'Other'};

export function Remedies({reference, username, status}: {reference: string; username: string; status: string}) {
  const [page, setPage] = useState(1);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const endpoint = 'complaints/' + reference + '/remedies/';
  const key = ['remedies', username, reference];
  const remedies = useQuery({queryKey: [...key, status, page], queryFn: () => api<Page>(endpoint + '?page=' + page)});

  async function save(event: FormEvent<HTMLFormElement>, path = '') {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    if (values.amount === '') delete values.amount;
    setBusy(true);
    setError('');
    try {
      await api(endpoint + path, values);
      form.reset();
      await client.invalidateQueries({queryKey: key});
    } catch (err) {setError(err instanceof Error ? err.message : 'The obligation could not be saved.');}
    finally {setBusy(false);}
  }

  return <section className="panel workflow">
    <h2>Remedy obligations</h2>
    {remedies.isPending && <p role="status">Loading obligations…</p>}
    {(remedies.error || error) && <p className="error" role="alert">{remedies.error?.message || error}</p>}
    {remedies.data && <>
      {remedies.data.results.length ? <ul className="case-entries">{remedies.data.results.map(remedy => <li key={remedy.id}>
        <span className="status">{remedy.state}</span><h3>{kinds[remedy.kind as keyof typeof kinds]}</h3>
        <p>{remedy.description}</p><p>Due {remedy.deadline}{remedy.amount && ' · ' + remedy.currency + ' ' + remedy.amount}</p>
        {remedies.data?.can_assess && ['agreed', 'partial', 'noncompliant'].includes(remedy.state) && <details>
          <summary>Record compliance assessment</summary>
          <form onSubmit={event => save(event, remedy.id + '/assess/')}>
            <label>Finding <select name="finding">{Object.entries(outcomes).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
            <label>Evidence and findings <textarea name="note" required maxLength={4000}/></label>
            <button disabled={busy}>Record finding</button>
          </form>
        </details>}
      </li>)}</ul> : <p>No remedy obligations to display.</p>}
      {(page > 1 || remedies.data.next) && <div className="pagination">
        <button disabled={!remedies.data.previous} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page}</span>
        <button disabled={!remedies.data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div>}
      {remedies.data.can_propose && <form onSubmit={event => save(event)}>
        <h3>Propose an obligation</h3>
        <label>Remedy <select name="kind">{Object.entries(kinds).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label>Description <textarea name="description" required maxLength={4000}/></label>
        <label>Due date <input name="deadline" type="date" required/></label>
        <label>Amount <input name="amount" type="number" min="0.01" step="0.01"/></label>
        <label>Currency <select name="currency"><option value="">No financial amount</option><option>USD</option><option>ZWG</option><option>ZAR</option></select></label>
        <button disabled={busy}>Record proposed obligation</button>
      </form>}
    </>}
  </section>;
}
