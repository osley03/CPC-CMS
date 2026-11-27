import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';
type Suggestion = {id: number; mode: string; model_name: string; result: string; decision: string};
type Page = {results: Suggestion[]; configured: boolean; next: string | null; previous: string | null};
const modes: Record<string, string> = {summary: 'Summarise', category: 'Suggest a category', routing: 'Suggest routing',
  response: 'Draft a response', investigation: 'Draft an investigation summary', translation: 'Translate', urgency: 'Identify urgency signals'};

export function Advisory({ reference, username, canReview }: {reference: string; username: string; canReview: boolean}) {
  const [opened, setOpened] = useState(false);
  const [page, setPage] = useState(1);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const client = useQueryClient();
  const key = ['advisory', username, reference];
  const endpoint = 'complaints/' + reference + '/advice/';
  const result = useQuery({queryKey: [...key, page], queryFn: () => api<Page>(endpoint + '?page=' + page), enabled: opened});
  async function send(path: string, values: unknown) {
    setError(''); setBusy(true);
    try {
      await api(path, values);
      await client.invalidateQueries({queryKey: key});
      return true;
    } catch (err) {setError(err instanceof Error ? err.message : 'Unable to use the advisor.'); return false;}
    finally {setBusy(false);}
  }
  async function request(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = new FormData(form);
    if (await send(endpoint, {...Object.fromEntries(values), redacted: values.has('redacted')})) {
      form.reset();
      setPage(1);
    }
  }
  const data = result.data;
  return <details className="panel workflow" onToggle={event => setOpened(event.currentTarget.open)}>
    <summary>Case advisory</summary>
    {(error || result.error) && <p className="error" role="alert">{error || result.error?.message}</p>}
    {opened && result.isPending && <p role="status">Loading advisory workspace…</p>}
    {data && <>
      {!data.configured && <p>Institutional AI advisory is unavailable until an approved service is configured.</p>}
      {data.configured && <form className="workflow" onSubmit={request}>
        <label>Request type <select name="mode">{Object.entries(modes).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
        <label>Redacted excerpt <textarea name="excerpt" rows={5} maxLength={8000} required/></label>
        <label>I removed identifying and confidential information from this excerpt <input name="redacted" type="checkbox" required/></label>
        <button disabled={busy}>{busy ? 'Submitting…' : 'Request suggestion'}</button>
      </form>}
      {data.results.length ? <ul className="case-entries">{data.results.map(item => <li key={item.id}>
        <h3>{modes[item.mode]}</h3><p>{item.model_name} · {item.decision || 'Awaiting review'}</p>
        <p>{item.result}</p>
        {canReview && !item.decision && <div className="actions">
          <button disabled={busy} onClick={() => send(endpoint + item.id + '/review/', {decision: 'accepted'})}>Accept for reference</button>
          <button disabled={busy} onClick={() => send(endpoint + item.id + '/review/', {decision: 'discarded'})}>Discard suggestion</button>
        </div>}
      </li>)}</ul> : <p>No suggestions have been recorded.</p>}
      {(page > 1 || data.next) && <div className="pagination">
        <button disabled={!data.previous} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page}</span>
        <button disabled={!data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div>}
    </>}
  </details>;
}
