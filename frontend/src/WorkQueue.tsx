import { Link } from 'react-router-dom';
import { useState, type FormEvent } from 'react';
import { useQuery } from '@tanstack/react-query';
import { api } from './api';

type QueueEntry = {id: number; reference: string; subject: string; body: string; kind: string; created_at: string; due_at: string | null; end_at: string | null; completed_at: string | null; cancelled_at: string | null; author: string; assigned_to: string | null; task_status: string; priority: string; completion_note: string};
const labels = {messages: 'Messages', tasks: 'Tasks & follow-ups', appointments: 'Appointments & calendar', outcomes: 'Resolutions & feedback'};

export function WorkQueue({queue, username, administrator = false}: {queue: keyof typeof labels; username: string; administrator?: boolean}) {
  const result = useQuery({queryKey: ['queue', queue, username], queryFn: () => api<{results: QueueEntry[]}>('queues/' + queue + '/')});
  const overdue = queue === 'tasks' ? (result.data?.results ?? []).filter(entry => entry.due_at && new Date(entry.due_at) < new Date() && !entry.completed_at && !entry.cancelled_at) : [];
  const remaining = queue === 'tasks' ? (result.data?.results ?? []).filter(entry => !overdue.some(item => item.id === entry.id)) : (result.data?.results ?? []);
  const [sending, setSending] = useState(false); const [sendError, setSendError] = useState('');
  const complaints = useQuery({enabled: queue === 'messages' || queue === 'tasks', queryKey: ['queue-complaints', username], queryFn: () => api<{results:{reference:string; subject:string}[]}>('complaints/?page_size=100')});
  async function sendMessage(event: FormEvent<HTMLFormElement>) { event.preventDefault(); const form=event.currentTarget; const data=Object.fromEntries(new FormData(form)); const reference=String(data.reference); delete data.reference; if (typeof data.due_at === 'string' && data.due_at) data.due_at = new Date(data.due_at).toISOString(); setSending(true); setSendError(''); try { await api('complaints/'+reference+'/activity/', {kind: queue === 'tasks' ? 'task' : 'message', ...data}); form.reset(); await result.refetch(); } catch (err) {setSendError(err instanceof Error ? err.message : 'Unable to save the item.');} finally {setSending(false);} }
  async function updateTask(entry: QueueEntry, event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = Object.fromEntries(new FormData(form));
    setSending(true); setSendError('');
    try {
      await api('complaints/' + entry.reference + '/activity/' + entry.id + '/task/', data);
      form.reset();
      await result.refetch();
    } catch (err) {
      setSendError(err instanceof Error ? err.message : 'Unable to update the task.');
    } finally { setSending(false); }
  }
  return <section className="panel">
    <div className="section-head"><div><p className="eyebrow">Complaint activity</p><h1>{labels[queue]}</h1><p>Records are linked to their complaint and can be acted on from the complaint workspace.</p></div></div>
    {result.isPending && <p role="status">Loading {labels[queue].toLowerCase()}…</p>}
    {result.error && <p className="error" role="alert">{result.error.message}</p>}
    {queue === 'messages' && <form className="workflow" onSubmit={sendMessage}><h2>{administrator ? 'Send consumer case update' : 'New complaint message'}</h2>{administrator && <p className="hint">This message is consumer-facing. Use it for investigation progress, requests, procedures, appointments, resolutions, or the next steps on the selected case.</p>}<label>Complaint <select name="reference" required defaultValue=""><option value="">Choose a complaint</option>{complaints.data?.results.map(item => <option key={item.reference} value={item.reference}>{item.subject}</option>)}</select></label><label>Subject <input name="subject" required maxLength={180} placeholder={administrator ? 'For example: Investigation update' : undefined}/></label><label>{administrator ? 'Consumer update' : 'Message'} <textarea name="body" required maxLength={12000}/></label>{sendError && <p className="error">{sendError}</p>}<button disabled={sending}>{sending ? 'Sending…' : administrator ? 'Send update to consumer' : 'Send message'}</button></form>}
    {queue === 'tasks' && <form className="workflow" onSubmit={sendMessage}><h2>Create task or follow-up</h2><label>Complaint <select name="reference" required defaultValue=""><option value="">Choose a complaint</option>{complaints.data?.results.map(item => <option key={item.reference} value={item.reference}>{item.subject}</option>)}</select></label><label>Task title <input name="subject" required maxLength={180}/></label><label>Instructions <textarea name="body" required maxLength={12000}/></label><label>Due date and time <input name="due_at" type="datetime-local" required/></label><label>Priority <select name="priority" defaultValue="normal"><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>{sendError && <p className="error">{sendError}</p>}<button disabled={sending}>{sending ? 'Creating…' : 'Create task'}</button></form>}
    {overdue.length > 0 && <section className="overdue-queue"><h2>Overdue tasks</h2><ol className="case-entries">{overdue.map(entry => <li key={entry.id}>
      <span className="status">Overdue</span><h3><Link to={'/complaints/' + entry.reference}>{entry.subject}</Link></h3><p>{entry.body}</p><small>Due {new Date(entry.due_at!).toLocaleString('en-GB')}</small>
    </li>)}</ol></section>}
    {result.data && (remaining.length ? <ol className="case-entries">{remaining.map(entry => <li key={entry.id}>
      <span className="status">{entry.kind.replaceAll('_', ' ')}</span><h2><Link to={'/complaints/' + entry.reference}>{entry.subject}</Link></h2>
      <p>{entry.body}</p><small>{entry.author} · {new Date(entry.created_at).toLocaleString('en-GB')}</small>
      {entry.kind === 'task' && <p>{entry.priority} priority · {entry.task_status.replaceAll('_', ' ')} · Assigned to {entry.assigned_to ?? 'Unassigned'}</p>}
      {entry.due_at && <p>Due: {new Date(entry.due_at).toLocaleString('en-GB')}</p>}
      {entry.completed_at && <p>Completed</p>}{entry.cancelled_at && <p>Cancelled</p>}
      {queue === 'tasks' && administrator && !entry.completed_at && !entry.cancelled_at && <details className="workflow"><summary>Update task</summary><form onSubmit={event => void updateTask(entry, event)}>
        <label>Status <select name="task_status" defaultValue={entry.task_status}><option value="pending">Pending</option><option value="in_progress">In progress</option><option value="blocked">Blocked</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></label>
        <label>Priority <select name="priority" defaultValue={entry.priority}><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
        <label>Completion or blocker note <textarea name="completion_note" maxLength={4000} defaultValue={entry.completion_note}/></label>
        <button disabled={sending}>Save task update</button>
      </form></details>}
    </li>)}</ol> : <p>No {labels[queue].toLowerCase()} to display.</p>)}
  </section>;
}
