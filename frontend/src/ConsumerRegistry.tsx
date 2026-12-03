import { useState, type FormEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from './api';

type Consumer = {id: number; username: string; email: string; full_name: string; telephone: string; province: string; district: string; date_joined: string; complaint_count: number; active_complaint_count: number; resolved_complaint_count: number};
type Result = {count: number; results: Consumer[]; next: string | null; previous: string | null};

export function ConsumerRegistry({ username }: { username: string }) {
  const [search, setSearch] = useState('');
  const [submittedSearch, setSubmittedSearch] = useState('');
  const registry = useQuery({queryKey: ['consumer-registry', username, submittedSearch], queryFn: () => api<Result>('consumer-registry/?search=' + encodeURIComponent(submittedSearch))});
  return <section><div className="section-head"><div><p className="eyebrow">Administrator portal</p><h1>Consumer registry</h1><p>Authorised consumer contact and complaint history records.</p></div></div>
    <section className="panel"><form className="filters" onSubmit={(event: FormEvent) => { event.preventDefault(); setSubmittedSearch(search); }}><label>Search consumers <input value={search} onChange={event => setSearch(event.target.value)} placeholder="Name, email or telephone"/></label><button>Search</button></form>
      {registry.isPending && <p role="status">Loading consumer records…</p>}{registry.error && <p className="error" role="alert">{registry.error.message}</p>}
      {registry.data && (registry.data.results.length ? <div className="table-scroll"><table><thead><tr><th>Consumer</th><th>Contact</th><th>Location</th><th>Complaints</th><th>Active</th><th>Resolved</th></tr></thead><tbody>{registry.data.results.map(consumer => <tr key={consumer.id}><td><strong>{consumer.full_name}</strong><small>{consumer.email}</small></td><td>{consumer.telephone || '—'}</td><td>{[consumer.district, consumer.province].filter(Boolean).join(', ') || '—'}</td><td>{consumer.complaint_count}</td><td>{consumer.active_complaint_count}</td><td>{consumer.resolved_complaint_count}</td></tr>)}</tbody></table></div> : <p>No consumer records match this search.</p>)}</section>
  </section>;
}
