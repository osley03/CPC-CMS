import { useState, type FormEvent } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, type ComplaintPage, type User } from './api';

type Appointment = {id: number; reference: string; subject: string; body: string; created_at: string; due_at: string | null; end_at: string | null; completed_at: string | null; cancelled_at: string | null; author: string};

const prettyDate = (value: string | null) => value ? new Date(value).toLocaleString('en-GB', {dateStyle: 'medium', timeStyle: 'short', timeZone: 'Africa/Harare'}) + ' Harare time' : 'To be confirmed';
const calendarDate = (value: string) => new Intl.DateTimeFormat('en-GB', {weekday: 'short', day: 'numeric', month: 'short', timeZone: 'Africa/Harare'}).format(new Date(value));

export function Appointments({ user }: { user: User }) {
  const client = useQueryClient();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [calendarMode, setCalendarMode] = useState<'day' | 'week' | 'month'>('week');
  const isAdministrator = user.roles.includes('administrator');
  const appointments = useQuery({queryKey: ['appointments', user.username], queryFn: () => api<{results: Appointment[]}>('queues/appointments/')});
  const complaints = useQuery({queryKey: ['appointment-complaints', user.username], queryFn: () => api<ComplaintPage>('complaints/?page=1&ordering=-updated_at')});
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    const reference = String(values.reference ?? '');
    if (!reference) return;
    for (const field of ['due_at', 'end_at']) {
      const value = values[field];
      if (typeof value === 'string' && value) values[field] = new Date(value).toISOString();
    }
    delete values.reference;
    setBusy(true); setError('');
    try {
      await api('complaints/' + reference + '/activity/', {kind: 'appointment', ...values});
      form.reset();
      await Promise.all([client.invalidateQueries({queryKey: ['appointments', user.username]}), client.invalidateQueries({queryKey: ['queue-summary', user.username]})]);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : 'The appointment request could not be saved.');
    } finally { setBusy(false); }
  }
  const now = new Date();
  const end = new Date(now);
  if (calendarMode === 'day') end.setDate(end.getDate() + 1);
  if (calendarMode === 'week') end.setDate(end.getDate() + 7);
  if (calendarMode === 'month') end.setMonth(end.getMonth() + 1);
  const scheduled = (appointments.data?.results ?? []).filter(item => item.due_at && !item.cancelled_at && !item.completed_at && new Date(item.due_at) >= now && new Date(item.due_at) < end);
  return <section>
    <div className="section-head"><div><p className="eyebrow">Complaint activity</p><h1>Appointments & calendar</h1><p>{isAdministrator ? 'Schedule and manage complaint consultations, discussions and mediation sessions.' : 'Request a consultation or complaint discussion, then follow any confirmed appointment here.'}</p></div></div>
    <section className="panel"><h2>{isAdministrator ? 'Schedule an appointment' : 'Request an appointment'}</h2><form className="appointment-form" onSubmit={submit}>
      <label>Complaint <select name="reference" required defaultValue=""><option value="">Choose a complaint</option>{complaints.data?.results.map(complaint => <option value={complaint.reference} key={complaint.reference}>{complaint.reference} · {complaint.subject}</option>)}</select></label>
      <label>{isAdministrator ? 'Appointment subject' : 'Reason for appointment'}<input name="subject" maxLength={180} required placeholder={isAdministrator ? 'Complaint consultation' : 'Discuss my complaint'}/></label>
      <label>Details <textarea name="body" rows={3} maxLength={12000} required placeholder="Include any relevant context or access needs."/></label>
      <div className="two-fields"><label>{isAdministrator ? 'Start date and time' : 'Preferred date and time'}<input name="due_at" type="datetime-local" required/></label><label>{isAdministrator ? 'End date and time' : 'Preferred end time'}<input name="end_at" type="datetime-local" required/></label></div>
      <button disabled={busy || complaints.isPending}>{busy ? 'Saving…' : isAdministrator ? 'Schedule appointment' : 'Request appointment'}</button>
    </form>{complaints.error && <p className="error" role="alert">{complaints.error.message}</p>}{error && <p className="error" role="alert">{error}</p>}</section>
    <section className="panel calendar-panel"><div className="section-head"><div><h2>Calendar</h2><p>Upcoming complaint-linked appointments.</p></div><div className="calendar-switch" role="group" aria-label="Calendar view"><button type="button" className={calendarMode === 'day' ? 'active' : ''} onClick={() => setCalendarMode('day')}>Day</button><button type="button" className={calendarMode === 'week' ? 'active' : ''} onClick={() => setCalendarMode('week')}>Week</button><button type="button" className={calendarMode === 'month' ? 'active' : ''} onClick={() => setCalendarMode('month')}>Month</button></div></div>{scheduled.length ? <ol className="calendar-list">{scheduled.map(item => <li key={item.id}><time dateTime={item.due_at ?? undefined}>{calendarDate(item.due_at!)}</time><Link to={'/complaints/' + item.reference}>{item.subject}</Link><small>{prettyDate(item.due_at)}</small></li>)}</ol> : <p>No upcoming appointments in this {calendarMode} view.</p>}</section>
    <section className="panel"><h2>Your appointment activity</h2>{appointments.isPending && <p role="status">Loading appointments…</p>}{appointments.error && <p className="error" role="alert">{appointments.error.message}</p>}{appointments.data && (appointments.data.results.length ? <ol className="case-entries">{appointments.data.results.map(appointment => <li key={appointment.id}><span className="status">{appointment.cancelled_at ? 'Cancelled' : appointment.completed_at ? 'Completed' : 'Appointment'}</span><h3><Link to={'/complaints/' + appointment.reference}>{appointment.subject}</Link></h3><p>{appointment.body}</p><small>{prettyDate(appointment.due_at)}{appointment.end_at ? ` – ${prettyDate(appointment.end_at)}` : ''}</small><p><Link to={'/complaints/' + appointment.reference}>Open complaint to reschedule, cancel or record the outcome</Link></p></li>)}</ol> : <p>No appointments have been requested or scheduled.</p>)}</section>
  </section>;
}
