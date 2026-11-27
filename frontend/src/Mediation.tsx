import { useState, type FormEvent, type ReactNode } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Session = {id: number; scheduled_for: string; venue: string; recorded_at: string | null; internal_notes?: string; consumer_attended?: boolean; supplier_attended?: boolean};
type Proposal = {id: number; reference: string; terms: string; consumer_decision: string; supplier_decision: string};
type MediationData = {party: string; can_start: boolean; disclosures?: {id: number; supplier__name: string}[];
  case: null | {result: string; sessions: Session[]; proposals: Proposal[]}};

function Action({operation, label, send, children}: {operation: string; label: string; send: (data: object) => Promise<boolean>; children: ReactNode}) {
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values: Record<string, unknown> = Object.fromEntries(new FormData(form));
    if (typeof values.scheduled_for === 'string') values.scheduled_for = new Date(values.scheduled_for).toISOString();
    if (operation === 'attendance') {
      values.consumer_attended = Boolean(values.consumer_attended);
      values.supplier_attended = Boolean(values.supplier_attended);
    }
    setBusy(true);
    try {if (await send({operation, ...values})) form.reset();} finally {setBusy(false);}
  }
  return <form className="workflow" onSubmit={submit}>{children}<button disabled={busy}>{label}</button></form>;
}

export function Mediation({endpoint, username}: {endpoint: string; username: string}) {
  const [opened, setOpened] = useState(false);
  const [error, setError] = useState('');
  const client = useQueryClient();
  const key = ['mediation', username, endpoint];
  const query = useQuery({queryKey: key, queryFn: () => api<MediationData>(endpoint), enabled: opened});
  async function send(values: object) {
    setError('');
    try {
      await api(endpoint, values);
      await client.invalidateQueries({queryKey: key});
      return true;
    } catch (err) {setError(err instanceof Error ? err.message : 'The mediation action failed.'); return false;}
  }
  const data = query.data;
  const active = data?.case?.result === 'open';
  const mediator = data?.party === 'mediator';
  const latest = data?.case?.proposals[0];

  return <details className="panel workflow" onToggle={e => setOpened(e.currentTarget.open)}>
    <summary>Mediation</summary>
    {opened && query.isPending && <p role="status">Loading mediation…</p>}
    {(error || query.error) && <p className="error" role="alert">{error || query.error?.message}</p>}
    {data && !data.case && <p>No mediation has been registered for this dispute.</p>}
    {data?.can_start && (data.disclosures?.length ? <Action operation="start" label="Register mediation" send={send}>
      <label>Supplier disclosure <select name="disclosure">{data.disclosures.map(disclosure =>
        <option key={disclosure.id} value={disclosure.id}>{disclosure.supplier__name}</option>)}</select></label>
    </Action> : <p>A formal supplier disclosure is required before mediation can begin.</p>)}
    {data?.case && <>
      <p className="status">{data.case.result === 'agreed' ? 'Settlement agreed' : data.case.result}</p>
      <h3>Sessions</h3>
      {data.case.sessions.length ? <ul className="case-entries">{data.case.sessions.map(row => <li key={row.id}>
        <strong>{row.venue}</strong><p>{new Date(row.scheduled_for).toLocaleString('en-GB', {timeZone: 'Africa/Harare'})} Harare time</p>
        {row.internal_notes && <p>{row.internal_notes}</p>}
        {mediator && active && !row.recorded_at && new Date(row.scheduled_for) <= new Date() && <Action operation="attendance" label="Record attendance" send={send}>
          <input name="session" value={row.id} type="hidden"/>
          <label>Consumer attended <input type="checkbox" name="consumer_attended"/></label>
          <label>Supplier attended <input type="checkbox" name="supplier_attended"/></label>
          <label>Internal discussion notes <textarea name="internal_notes" maxLength={12000} required/></label>
        </Action>}
      </li>)}</ul> : <p>No sessions scheduled.</p>}
      {mediator && active && <Action operation="session" label="Schedule mediation" send={send}>
        <label>Time in your local timezone <input type="datetime-local" name="scheduled_for" required/></label>
        <label>Venue or joining instructions <input name="venue" maxLength={220} required/></label>
      </Action>}
      <h3 className="workflow">Settlement proposals</h3>
      {data.case.proposals.length ? <ul className="case-entries">{data.case.proposals.map(proposal => <li key={proposal.id}>
        <strong>{proposal.reference}</strong><p>{proposal.terms}</p>
        <p>Consumer {proposal.consumer_decision || 'pending'} · Supplier {proposal.supplier_decision || 'pending'}</p>
        {active && latest?.id === proposal.id && ![proposal.consumer_decision, proposal.supplier_decision].includes('reject') &&
          ((data.party === 'consumer' && !proposal.consumer_decision) || (data.party === 'supplier' && !proposal.supplier_decision)) &&
          <Action operation="decision" label="Record settlement decision" send={send}>
            <input name="proposal" type="hidden" value={proposal.id}/>
            <label>Decision <select name="decision"><option value="accept">Accept terms</option><option value="reject">Reject terms</option></select></label>
          </Action>}
      </li>)}</ul> : <p>No settlement has been proposed.</p>}
      {mediator && active && (!latest || [latest.consumer_decision, latest.supplier_decision].includes('reject')) &&
        <Action operation="proposal" label="Submit settlement proposal" send={send}>
          <label>Proposed terms <textarea name="terms" maxLength={12000} required/></label>
        </Action>}
      {mediator && active && <details><summary>Record an unsuccessful mediation</summary>
        <Action operation="unsuccessful" label="Record outcome" send={send}><label>Reason <textarea name="note" maxLength={4000} required/></label></Action>
      </details>}
    </>}
  </details>;
}
