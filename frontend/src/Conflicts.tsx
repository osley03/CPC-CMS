import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Conflict = {id: number; administrator__username: string; details: string; recused_at: string | null; created_at: string};

export function Conflicts({reference, username}: {reference: string; username: string}) {
  const client = useQueryClient(); const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  const endpoint = 'complaints/' + reference + '/conflicts/';
  const query = useQuery({queryKey: ['conflicts', username, reference], queryFn: () => api<{results: Conflict[]}>(endpoint)});
  async function declare(event: FormEvent<HTMLFormElement>) {
    event.preventDefault(); const form = event.currentTarget; setBusy(true); setError('');
    try { await api(endpoint, {...Object.fromEntries(new FormData(form)), recuse: new FormData(form).has('recuse')}); form.reset(); await client.invalidateQueries({queryKey: ['conflicts', username, reference]}); }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to record the declaration.'); } finally { setBusy(false); }
  }
  return <section className="panel workflow"><h2>Conflicts of interest</h2><p>Declare any actual, potential, or perceived conflict before continuing work on this complaint.</p>{query.isPending && <p role="status">Loading declarations…</p>}{(query.error || error) && <p className="error" role="alert">{query.error?.message || error}</p>}{query.data?.results.length ? <ul className="case-entries">{query.data.results.map(item => <li key={item.id}><strong>{item.administrator__username}</strong><p>{item.details}</p><small>{item.recused_at ? 'Recused ' + new Date(item.recused_at).toLocaleString('en-GB') : 'Declared without recusal'}</small></li>)}</ul> : <p>No conflicts have been declared.</p>}<form onSubmit={declare}><label>Declaration <textarea name="details" required maxLength={4000}/></label><label>Recuse me from further work on this complaint <input name="recuse" type="checkbox" defaultChecked/></label><button disabled={busy}>Record declaration</button></form></section>;
}
