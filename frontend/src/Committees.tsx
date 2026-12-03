import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Committee = {id: number; name: string; mandate: string; province: string; active: boolean; member_count: number};
type Page = {results: Committee[]};
const provinces = {harare: 'Harare', bulawayo: 'Bulawayo', manicaland: 'Manicaland', masvingo: 'Masvingo', midlands: 'Midlands', 'mash-central': 'Mashonaland Central', 'mash-east': 'Mashonaland East', 'mash-west': 'Mashonaland West', 'mat-north': 'Matabeleland North', 'mat-south': 'Matabeleland South'};

export function Committees({username}: {username: string}) {
  const client = useQueryClient();
  const query = useQuery({queryKey: ['committees', username], queryFn: () => api<Page>('committees/')});
  const [selected, setSelected] = useState<Committee | null>(null);
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false);
  async function save(path: string, values: unknown) {
    setBusy(true); setError('');
    try { await api(path, values); await client.invalidateQueries({queryKey: ['committees', username]}); return true; }
    catch (err) { setError(err instanceof Error ? err.message : 'Unable to save committee information.'); return false; }
    finally { setBusy(false); }
  }
  return <section className="panel"><div className="section-head"><div><p className="eyebrow">Institutional oversight</p><h1>Committee management</h1><p>Create committees, maintain their Administrator membership, assign complaints, and record meeting outcomes.</p></div></div>
    {error && <p className="error" role="alert">{error}</p>}{query.isPending && <p role="status">Loading committees…</p>}{query.error && <p className="error" role="alert">{query.error.message}</p>}
    {query.data && <ul className="case-entries">{query.data.results.map(committee => <li key={committee.id}><strong>{committee.name}</strong><p>{committee.mandate || 'No mandate recorded.'}</p><small>{committee.province ? provinces[committee.province as keyof typeof provinces] : 'National'} · {committee.member_count} members · {committee.active ? 'Active' : 'Inactive'}</small><p><button type="button" onClick={() => setSelected(committee)}>Open committee workspace</button></p></li>)}</ul>}
    <form className="workflow" onSubmit={async event => { event.preventDefault(); const form = event.currentTarget; if (await save('committees/', {...Object.fromEntries(new FormData(form)), active: form.elements.namedItem('active') instanceof HTMLInputElement && (form.elements.namedItem('active') as HTMLInputElement).checked})) form.reset(); }}>
      <h2>Create committee</h2><label>Name <input name="name" required maxLength={180}/></label><label>Mandate <textarea name="mandate" maxLength={12000}/></label><label>Province <select name="province"><option value="">National / cross-province</option>{Object.entries(provinces).map(([value, label]) => <option value={value} key={value}>{label}</option>)}</select></label><label>Active <input name="active" type="checkbox" defaultChecked/></label><button disabled={busy}>Create committee</button>
    </form>
    {selected && <CommitteeWorkspace committee={selected} busy={busy} save={save} close={() => setSelected(null)}/>} 
  </section>;
}

function CommitteeWorkspace({committee, save, busy, close}: {committee: Committee; save: (path: string, values: unknown) => Promise<boolean>; busy: boolean; close: () => void}) {
  const members = useQuery({queryKey: ['committee-members', committee.id], queryFn: () => api<{results: {id: number; user__username: string}[]}>('committees/' + committee.id + '/members/')});
  const assignments = useQuery({queryKey: ['committee-assignments', committee.id], queryFn: () => api<{results: {id: number; complaint__reference: string; complaint__subject: string; reason: string}[]}>('committees/' + committee.id + '/assignments/')});
  const meetings = useQuery({queryKey: ['committee-meetings', committee.id], queryFn: () => api<{results: {id: number; scheduled_for: string; agenda: string; minutes: string}[]}>('committees/' + committee.id + '/meetings/')});
  return <section className="workflow committee-workspace"><div className="section-head"><h2>{committee.name}</h2><button type="button" className="secondary-button" onClick={close}>Close workspace</button></div>
    <div className="detail-grid"><section><h3>Members</h3>{members.data?.results.map(member => <p key={member.id}>{member.user__username}</p>) || <p>No members recorded.</p>}<form onSubmit={async event => { event.preventDefault(); if (await save('committees/' + committee.id + '/members/', Object.fromEntries(new FormData(event.currentTarget)))) { event.currentTarget.reset(); await members.refetch(); } }}><label>Administrator email <input type="email" name="email" required/></label><button disabled={busy}>Add member</button></form></section>
      <section><h3>Complaint assignments</h3>{assignments.data?.results.map(item => <p key={item.id}><strong>{item.complaint__subject}</strong><br/><small>{item.complaint__reference}</small></p>) || <p>No complaints assigned.</p>}<form onSubmit={async event => { event.preventDefault(); if (await save('committees/' + committee.id + '/assignments/', Object.fromEntries(new FormData(event.currentTarget)))) { event.currentTarget.reset(); await assignments.refetch(); } }}><label>Complaint reference <input name="reference" required/></label><label>Reason <textarea name="reason" maxLength={4000}/></label><button disabled={busy}>Assign complaint</button></form></section></div>
    <section><h3>Meetings</h3>{meetings.data?.results.map(item => <article className="panel" key={item.id}><strong>{new Date(item.scheduled_for).toLocaleString('en-GB')}</strong><p>{item.agenda}</p>{item.minutes && <p>{item.minutes}</p>}</article>) || <p>No meetings recorded.</p>}<form onSubmit={async event => { event.preventDefault(); const form = event.currentTarget; const values = Object.fromEntries(new FormData(form)); if (typeof values.scheduled_for === 'string') values.scheduled_for = new Date(values.scheduled_for).toISOString(); if (await save('committees/' + committee.id + '/meetings/', values)) { form.reset(); await meetings.refetch(); } }}><label>Date and time <input type="datetime-local" name="scheduled_for" required/></label><label>Agenda <textarea name="agenda" maxLength={12000} required/></label><label>Minutes / decisions <textarea name="minutes" maxLength={30000}/></label><button disabled={busy}>Record meeting</button></form></section>
  </section>;
}
