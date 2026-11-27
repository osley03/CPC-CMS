import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Record = { id: number; jurisdiction: string; eligibility: string; risk: string; rationale: string };
type Results = { results: Record[]; can_record: boolean; next: string | null; previous: string | null };

export function Assessment({ reference, username, status }: {reference: string; username: string; status: string}) {
  const [page, setPage] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const client = useQueryClient();
  const endpoint = 'complaints/' + reference + '/assessments/';
  const key = ['assessments', username, reference];
  const query = useQuery({ queryKey: [...key, status, page], queryFn: () => api<Results>(endpoint + '?page=' + page) });
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError('');
    try {
      await api(endpoint, Object.fromEntries(new FormData(form)));
      form.reset();
      setPage(1);
      await client.invalidateQueries({queryKey: key});
    } catch (err) { setError(err instanceof Error ? err.message : 'Assessment could not be recorded.'); }
    finally { setBusy(false); }
  }
  const data = query.data;
  return <section className="panel workflow">
    <h2>Intake assessment</h2>
    {query.isPending && <p role="status">Loading assessments…</p>}
    {(query.error || error) && <p role="alert" className="error">{query.error?.message || error}</p>}
    {data && <>
      {data.results.length ? <ul className="case-entries">{data.results.map(item => <li key={item.id}>
        <strong>{item.jurisdiction.replaceAll('_', ' ')} · {item.eligibility} · {item.risk} risk</strong>
        <p>{item.rationale}</p>
      </li>)}</ul> : <p>No assessment has been recorded.</p>}
      {(page > 1 || data.next) && <div className="pagination">
        <button disabled={!data.previous} onClick={() => setPage(page - 1)}>Previous assessment page</button>
        <button disabled={!data.next} onClick={() => setPage(page + 1)}>Next assessment page</button>
      </div>}
      {data.can_record && <form onSubmit={save}>
        <label>Jurisdiction <select name="jurisdiction"><option value="uncertain">Requires review</option><option value="in_scope">Within scope</option><option value="out_of_scope">Outside scope</option></select></label>
        <label>Eligibility <select name="eligibility"><option value="pending">Pending review</option><option value="eligible">Eligible</option><option value="ineligible">Ineligible</option></select></label>
        <label>Risk <select name="risk"><option value="routine">Routine</option><option value="elevated">Elevated</option><option value="urgent">Urgent</option></select></label>
        <label>Assessment rationale <textarea name="rationale" required maxLength={4000}/></label>
        <button disabled={busy}>Record assessment</button>
      </form>}
    </>}
  </section>;
}
