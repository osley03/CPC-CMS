import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from './api';

type Feedback = {id: number; reference: string; complaint_subject: string; consumer: string; overall: number; communication: number; resolution: number; comments: string; created_at: string};
type Page = {count: number; results: Feedback[]};
type Summary = {responses: number; overall: number | null; communication: number | null; resolution: number | null};

const rating = (score: number | null) => score === null ? '—' : `${score.toFixed(1)} / 5`;

export function ConsumerFeedback({ username }: { username: string }) {
  const [search, setSearch] = useState('');
  const [submittedSearch, setSubmittedSearch] = useState('');
  const feedback = useQuery({queryKey: ['consumer-feedback', username, submittedSearch], queryFn: () => api<Page>('consumer-feedback/?search=' + encodeURIComponent(submittedSearch))});
  const summary = useQuery({queryKey: ['consumer-feedback-summary', username], queryFn: () => api<Summary>('consumer-feedback/summary/')});
  return <section><div className="section-head"><div><p className="eyebrow">Institutional oversight</p><h1>Consumer feedback</h1><p>Consumer satisfaction and written feedback from concluded complaint records.</p></div></div>
    {summary.data && <div className="metrics"><article className="panel"><span>Responses</span><strong>{summary.data.responses}</strong></article><article className="panel"><span>Overall</span><strong>{rating(summary.data.overall)}</strong></article><article className="panel"><span>Communication</span><strong>{rating(summary.data.communication)}</strong></article><article className="panel"><span>Resolution</span><strong>{rating(summary.data.resolution)}</strong></article></div>}
    <section className="panel"><form className="filters" onSubmit={(event: FormEvent) => { event.preventDefault(); setSubmittedSearch(search); }}><label>Search feedback <input value={search} onChange={event => setSearch(event.target.value)} placeholder="Complaint, consumer or comment"/></label><button>Search</button></form>{feedback.isPending && <p role="status">Loading consumer feedback…</p>}{(feedback.error || summary.error) && <p className="error" role="alert">{feedback.error?.message || summary.error?.message}</p>}{feedback.data && (feedback.data.results.length ? <ol className="case-entries">{feedback.data.results.map(item => <li key={item.id}><span className="status">Overall {item.overall}/5 · Communication {item.communication}/5 · Resolution {item.resolution}/5</span><h2><Link to={'/complaints/' + item.reference}>{item.complaint_subject}</Link></h2><small>{item.consumer} · {new Date(item.created_at).toLocaleDateString('en-GB')}</small>{item.comments && <p>{item.comments}</p>}</li>)}</ol> : <p>No feedback matches this search.</p>)}</section>
  </section>;
}
