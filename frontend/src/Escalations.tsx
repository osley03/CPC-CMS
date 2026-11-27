import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { api } from './api';

type Escalation = {id: number; reference: string; subject: string; province: string; due_at: string; resolved_at: string | null; resolution: string};
type Results = {results: Escalation[]; previous: string | null; next: string | null};

export function Escalations({ username }: {username: string}) {
  const [page, setPage] = useState(1);
  const [saving, setSaving] = useState<number | null>(null);
  const [error, setError] = useState('');
  const client = useQueryClient();
  const key = ['escalations', username];
  const query = useQuery({queryKey: [...key, page], queryFn: () => api<Results>('escalations/?page=' + page)});
  async function resolve(event: FormEvent<HTMLFormElement>, id: number) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setError('');
    setSaving(id);
    try {
      await api('escalations/' + id + '/resolve/', {resolution: form.get('resolution')});
      await client.invalidateQueries({queryKey: key});
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to record resolution.'); }
    finally { setSaving(null); }
  }
  const data = query.data;
  return <section className="panel">
    <h1>Task escalations</h1>
    {query.isPending && <p role="status">Loading escalations…</p>}
    {(query.error || error) && <p role="alert" className="error">{query.error?.message || error}</p>}
    {data && <>
      {data.results.length ? <ul className="case-entries">{data.results.map(item => <li key={item.id}>
        <Link to={'/complaints/' + item.reference}>{item.subject}</Link>
        <p>Due {new Date(item.due_at).toLocaleString('en-ZW', {timeZone: 'Africa/Harare'})} · {item.resolved_at ? 'Resolved' : 'Open'}</p>
        {item.resolved_at ? <p>{item.resolution}</p> : <form onSubmit={event => resolve(event, item.id)}>
          <label>Resolution <textarea name="resolution" required maxLength={4000}/></label>
          <button disabled={saving !== null}>Resolve escalation</button>
        </form>}
      </li>)}</ul> : <p>No overdue tasks have been escalated in your provinces.</p>}
      {(page > 1 || data.next) && <div className="pagination">
        <button disabled={!data.previous} onClick={() => setPage(page - 1)}>Previous page</button>
        <button disabled={!data.next} onClick={() => setPage(page + 1)}>Next page</button>
      </div>}
    </>}
  </section>;
}