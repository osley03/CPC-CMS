import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from './api';

type QueueEntry = {id: number; reference: string; subject: string; body: string; kind: string; created_at: string; due_at: string | null; end_at: string | null; completed_at: string | null; cancelled_at: string | null; author: string};
const labels = {messages: 'Messages', tasks: 'Tasks & follow-ups', appointments: 'Appointments & calendar', outcomes: 'Resolutions & feedback'};

export function WorkQueue({queue, username}: {queue: keyof typeof labels; username: string}) {
  const result = useQuery({queryKey: ['queue', queue, username], queryFn: () => api<{results: QueueEntry[]}>('queues/' + queue + '/')});
  return <section className="panel">
    <div className="section-head"><div><p className="eyebrow">Complaint activity</p><h1>{labels[queue]}</h1><p>Records are linked to their complaint and can be acted on from the complaint workspace.</p></div></div>
    {result.isPending && <p role="status">Loading {labels[queue].toLowerCase()}…</p>}
    {result.error && <p className="error" role="alert">{result.error.message}</p>}
    {result.data && (result.data.results.length ? <ol className="case-entries">{result.data.results.map(entry => <li key={entry.id}>
      <span className="status">{entry.kind.replaceAll('_', ' ')}</span><h2><Link to={'/complaints/' + entry.reference}>{entry.subject}</Link></h2>
      <p>{entry.body}</p><small>{entry.author} · {new Date(entry.created_at).toLocaleString('en-GB')}</small>
      {entry.due_at && <p>Due: {new Date(entry.due_at).toLocaleString('en-GB')}</p>}
      {entry.completed_at && <p>Completed</p>}{entry.cancelled_at && <p>Cancelled</p>}
    </li>)}</ol> : <p>No {labels[queue].toLowerCase()} to display.</p>)}
  </section>;
}
