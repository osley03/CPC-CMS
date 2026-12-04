import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

const labels: Record<string, string> = {
  message: 'Message', information_request: 'Information request', information_response: 'Information response',
  investigation: 'Investigation activity', supplier_response: 'Supplier response', mediation: 'Mediation record',
  referral: 'Referral', escalation: 'Escalation', appointment: 'Appointment', task: 'Internal task',
  remedy_confirmation: 'Confirm remedy', review_request: 'Request review', reopening_request: 'Request reopening',
};
type Entry = {
  id: number; kind: string; subject: string; body: string; due_at: string | null; destination: string;
  end_at: string | null; completed_at: string | null; cancelled_at: string | null; can_schedule: boolean;
  created_at: string; mine: boolean; unread: boolean; answered: boolean; consumer_visible: boolean;
  assigned_to: {id: number; username: string} | null; task_status: string; priority: string; completion_note: string;
};
type ActivityPage = {
  next: string | null; previous: string | null; unread: number; can_survey: boolean;
  actions: string[]; results: Entry[]; open_requests: { id: number; subject: string }[]; task_assignees: {id: number; username: string}[];
};

export function CaseActivity({ reference, username, kinds }: { reference: string; username: string; kinds?: string[] }) {
  const [page, setPage] = useState(1);
  const [kind, setKind] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const key = ['activity', username, reference];
  const base = 'complaints/' + reference + '/';
  const kindQuery = kinds?.join(',') ?? '';
  const activity = useQuery({queryKey: [...key, page, kindQuery], queryFn: () => api<ActivityPage>(base + 'activity/?page=' + page + (kindQuery ? '&kind=' + encodeURIComponent(kindQuery) : ''))});

  async function send(path: string, body: unknown) {
    setError('');
    setBusy(true);
    try {
      await api(base + path, body);
      await client.invalidateQueries({queryKey: key});
      return true;
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The request failed.');
      return false;
    } finally {
      setBusy(false);
    }
  }
  async function add(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    if (values.assigned_to === '') delete values.assigned_to;
    for (const field of ['due_at', 'end_at']) {
      const value = values[field];
      if (typeof value === 'string' && value) values[field] = new Date(value).toISOString();
    }
    if (await send('activity/', values)) {
      form.reset();
      setKind('');
      setPage(1);
    }
  }
  const data = activity.data;
  const actions = data?.actions.filter(item => (!kinds || kinds.includes(item)) && (item !== 'information_response' || data.open_requests.length)) ?? [];
  return <section className="panel workflow">
    <h2>Case activity</h2>
    {activity.isPending && <p role="status">Loading case activity…</p>}
    {(activity.error || error) && <p role="alert" className="error">{activity.error?.message || error}</p>}
    {data && <>
      <p>{data.unread} unread · {data.open_requests.length} outstanding information requests</p>
      {data.results.length ? <ol className="case-entries">{data.results.map(entry => <li key={entry.id}>
        <span className="status">{labels[entry.kind]}{!entry.consumer_visible && ' · Staff only'}</span>
        <h3>{entry.subject}</h3>
        <small>{entry.mine ? 'You' : 'Case participant'} · {new Date(entry.created_at).toLocaleString('en-GB', {timeZone: 'Africa/Harare'})}</small>
        <p>{entry.body}</p>
        {entry.destination && <p>Destination {entry.destination}</p>}
        {entry.due_at && <p>Due {new Date(entry.due_at).toLocaleString('en-GB', {timeZone: 'Africa/Harare'})} Harare time</p>}
        {entry.kind === 'task' && <p>Assigned to {entry.assigned_to?.username ?? 'Unassigned'} · {entry.priority} priority · {entry.task_status.replaceAll('_', ' ')}</p>}
        {entry.kind === 'task' && entry.completion_note && <p>Completion note: {entry.completion_note}</p>}
        {entry.completed_at && <p>Completed</p>}
        {entry.cancelled_at && <p>Cancelled</p>}
        {entry.end_at && <p>Ends {new Date(entry.end_at).toLocaleString("en-GB", {timeZone: "Africa/Harare"})} Harare time</p>}
        {entry.can_schedule && <ScheduleControls entry={entry} busy={busy} onSubmit={(values) => send("activity/" + entry.id + "/schedule/", values)}/>}
        {entry.kind === 'task' && entry.can_schedule && <TaskControls entry={entry} assignees={data.task_assignees} busy={busy} onSubmit={(values) => send("activity/" + entry.id + "/task/", values)}/>}
        {entry.kind === 'information_request' && <p>{entry.answered ? 'Response received' : 'Awaiting a response'}</p>}
        {entry.consumer_visible && entry.unread && <button disabled={busy} onClick={() => send('activity-read/', {entry: entry.id})}>Mark as read</button>}
      </li>)}</ol> : <p>No activity has been recorded.</p>}
      <div className="pagination">
        <button disabled={!data.previous} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page}</span>
        <button disabled={!data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div>
      {actions.length > 0 && <form className="workflow" onSubmit={add}>
        <label>Activity type <select name="kind" value={kind} onChange={event => setKind(event.target.value)} required>
          <option value="">Choose an activity</option>{actions.map(action => <option value={action} key={action}>{labels[action]}</option>)}
        </select></label>
        {kind && <>
          <label>Subject <input name="subject" required maxLength={180}/></label>
          <label>Details <textarea name="body" required rows={3} maxLength={12000}/></label>
          {['referral', 'mediation'].includes(kind) && <label>Destination <input name="destination" required maxLength={180}/></label>}
          {['appointment', 'task'].includes(kind) && <label>Date and time in your local timezone <input name="due_at" required type="datetime-local"/></label>}
          {kind === 'task' && <label>Assign to <select name="assigned_to" defaultValue=""><option value="">Assign to me</option>{data.task_assignees.map(person => <option key={person.id} value={person.id}>{person.username}</option>)}</select></label>}
          {kind === 'task' && <label>Priority <select name="priority" defaultValue="normal"><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>}
          {kind === "appointment" && <label>End time in your local timezone <input name="end_at" required type="datetime-local"/></label>}
          {kind === 'information_response' && <label>Information request <select name="reply_to" required defaultValue="">
            <option value="">Choose a request</option>{data.open_requests.map(request => <option key={request.id} value={request.id}>{request.subject}</option>)}
          </select></label>}
          <button disabled={busy}>Save activity</button>
        </>}
      </form>}
      {data.can_survey && <form className="workflow" onSubmit={event => {
        event.preventDefault();
        void send('survey/', Object.fromEntries(new FormData(event.currentTarget)));
      }}>
        <h3>Rate your experience</h3>
        {[['overall', 'Overall satisfaction'], ['communication', 'Communication'], ['resolution', 'Resolution']].map(([name, label]) =>
          <label key={name}>{label}<select name={name} required defaultValue=""><option value="">Choose a rating</option>
            {[1, 2, 3, 4, 5].map(score => <option key={score} value={score}>{score} of 5</option>)}
          </select></label>
        )}
        <label>Comments <textarea name="comments" maxLength={4000}/></label>
        <button disabled={busy}>Submit feedback</button>
      </form>}
    </>}
  </section>;
}

function ScheduleControls({entry, busy, onSubmit}: {entry: Entry; busy: boolean; onSubmit: (values: unknown) => Promise<boolean>}) {
  const [operation, setOperation] = useState("complete");
  return <details className="workflow">
    <summary>{entry.kind === "task" ? "Manage task" : "Manage appointment"}</summary>
    <form onSubmit={async event => {
      event.preventDefault();
      const form = event.currentTarget;
      const values = Object.fromEntries(new FormData(form));
      for (const field of ["due_at", "end_at"]) {
        const value = values[field];
        if (typeof value === "string" && value) values[field] = new Date(value).toISOString();
      }
      if (await onSubmit(values)) form.reset();
    }}>
      <label>Schedule action <select name="operation" value={operation} onChange={event => setOperation(event.target.value)}>
        <option value="complete">Mark complete</option><option value="reschedule">Reschedule</option><option value="cancel">Cancel</option>
      </select></label>
      {operation === "reschedule" && <label>New date and time <input name="due_at" type="datetime-local" required/></label>}
      {operation === "reschedule" && entry.kind === "appointment" && <label>New end date and time <input name="end_at" type="datetime-local" required/></label>}
      <label>Reason <textarea name="reason" required maxLength={4000}/></label>
      <button disabled={busy}>Save schedule change</button>
    </form>
  </details>;
}

function TaskControls({entry, assignees, busy, onSubmit}: {entry: Entry; assignees: {id: number; username: string}[]; busy: boolean; onSubmit: (values: unknown) => Promise<boolean>}) {
  return <details className="workflow"><summary>Update responsibility and status</summary><form onSubmit={async event => {
    event.preventDefault(); const form = event.currentTarget; const values = Object.fromEntries(new FormData(form));
    if (values.assigned_to === '') delete values.assigned_to;
    if (await onSubmit(values)) form.reset();
  }}>
    <label>Assigned to <select name="assigned_to" defaultValue={entry.assigned_to?.id ?? ""}><option value="">Unassigned</option>{assignees.map(person => <option key={person.id} value={person.id}>{person.username}</option>)}</select></label>
    <label>Priority <select name="priority" defaultValue={entry.priority}><option value="normal">Normal</option><option value="high">High</option><option value="urgent">Urgent</option></select></label>
    <label>Status <select name="task_status" defaultValue={entry.task_status}><option value="pending">Pending</option><option value="in_progress">In progress</option><option value="blocked">Blocked</option><option value="completed">Completed</option><option value="cancelled">Cancelled</option></select></label>
    <label>Completion or blocker note <textarea name="completion_note" maxLength={4000} defaultValue={entry.completion_note}/></label>
    <button disabled={busy}>Update task</button>
  </form></details>;
}
