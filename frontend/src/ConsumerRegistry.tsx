import { useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from './api';

type Consumer = {id: number; username: string; email: string; full_name: string; telephone: string; province: string; district: string; date_joined: string; complaint_count: number; active_complaint_count: number; resolved_complaint_count: number; recent_complaints: {reference: string; subject: string; supplier: string; status: string; created_at: string; updated_at: string; due_at: string | null}[]};
type Result = {count: number; results: Consumer[]; next: string | null; previous: string | null};

export function ConsumerRegistry({ username }: { username: string }) {
  const [search, setSearch] = useState('');
  const [submittedSearch, setSubmittedSearch] = useState('');
  const registry = useQuery({queryKey: ['consumer-registry', username, submittedSearch], queryFn: () => api<Result>('consumer-registry/?search=' + encodeURIComponent(submittedSearch))});
  return <section><div className="section-head"><div><p className="eyebrow">Administrator portal</p><h1>Consumer registry</h1><p>Authorised consumer contact and complaint history records.</p></div></div>
    <section className="panel"><form className="filters" onSubmit={(event: FormEvent) => { event.preventDefault(); setSubmittedSearch(search); }}><label>Search consumers <input value={search} onChange={event => setSearch(event.target.value)} placeholder="Name, email or telephone"/></label><button>Search</button></form>
      {registry.isPending && <p role="status">Loading consumer records…</p>}{registry.error && <p className="error" role="alert">{registry.error.message}</p>}
      {registry.data && (registry.data.results.length ? <div className="table-scroll"><table><thead><tr><th>Consumer</th><th>Contact</th><th>Location</th><th>Complaints</th><th>Active</th><th>Resolved</th></tr></thead><tbody>{registry.data.results.map(consumer => <tr key={consumer.id}><td><Link to={'/consumer-registry/' + consumer.id}><strong>{consumer.full_name}</strong></Link><small>{consumer.email}</small></td><td>{consumer.telephone || '—'}</td><td>{[consumer.district, consumer.province].filter(Boolean).join(', ') || '—'}</td><td>{consumer.complaint_count}</td><td>{consumer.active_complaint_count}</td><td>{consumer.resolved_complaint_count}</td></tr>)}</tbody></table></div> : <p>No consumer records match this search.</p>)}</section>
  </section>;
}

export function ConsumerRecord({ username }: { username: string }) {
  const { id } = useParams();
  const record = useQuery({queryKey: ['consumer-record', username, id], queryFn: () => api<Consumer>('consumer-registry/' + id + '/')});
  return <section><Link to="/consumer-registry">Consumer registry</Link>{record.isPending && <p role="status">Loading consumer record…</p>}{record.error && <p className="error" role="alert">{record.error.message}</p>}{record.data && <><div className="section-head"><div><p className="eyebrow">Consumer registry</p><h1>{record.data.full_name}</h1><p>{record.data.email}{record.data.telephone ? ` · ${record.data.telephone}` : ''}</p></div></div><div className="metrics"><article className="panel"><span>Total complaints</span><strong>{record.data.complaint_count}</strong></article><article className="panel"><span>Active</span><strong>{record.data.active_complaint_count}</strong></article><article className="panel"><span>Resolved</span><strong>{record.data.resolved_complaint_count}</strong></article></div><section className="panel"><h2>Complaint history</h2>{record.data.recent_complaints.length ? <div className="table-scroll"><table><thead><tr><th>Reference</th><th>Subject</th><th>Supplier</th><th>Status</th><th>Last update</th></tr></thead><tbody>{record.data.recent_complaints.map(complaint => <tr key={complaint.reference}><td><Link to={'/complaints/' + complaint.reference}>{complaint.reference}</Link></td><td>{complaint.subject}</td><td>{complaint.supplier}</td><td>{complaint.status.replaceAll('_', ' ')}</td><td>{new Date(complaint.updated_at).toLocaleDateString('en-GB')}</td></tr>)}</tbody></table></div> : <p>No complaints have been recorded for this consumer.</p>}</section></>}</section>;
}
