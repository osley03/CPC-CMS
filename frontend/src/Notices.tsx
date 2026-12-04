import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Notice = { id: number; reference: string; subject: string; created_at: string; read_at: string | null };
type Result = { results: Notice[]; next: string | null; previous: string | null };

export function Notices({ username }: { username: string }) {
  const [page, setPage] = useState(1);
  const [error, setError] = useState('');
  const client = useQueryClient();
  const key = ['notices', username];
  const notices = useQuery({queryKey: [...key, page], queryFn: () => api<Result>('notices/?page=' + page)});
  async function mark(id: number) {
    setError('');
    try {
      await api('notices/' + id + '/read/', {});
      await client.invalidateQueries({queryKey: key});
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to mark notification as read.'); }
  }
  async function markAll() {
    setError('');
    try {
      await api('notices/read-all/', {});
      await client.invalidateQueries({queryKey: key});
    } catch (err) { setError(err instanceof Error ? err.message : 'Unable to mark notifications as read.'); }
  }
  return <section className="panel">
    <div className="section-head"><h1>Notifications</h1><button type="button" onClick={markAll}>Mark all as read</button></div>
    {notices.isPending && <p role="status">Loading notifications…</p>}
    {(notices.error || error) && <p role="alert" className="error">{notices.error?.message || error}</p>}
    {notices.data && <>
      {notices.data.results.length ? <ul className="case-entries">{notices.data.results.map(notice => <li key={notice.id}>
        <Link to={'/complaints/' + notice.reference}>{notice.subject}</Link>
        <p><strong>Complaint reference:</strong> {notice.reference}</p>
        <p>{new Date(notice.created_at).toLocaleString('en-GB', {timeZone: 'Africa/Harare'})} Harare time</p>
        {!notice.read_at && <button onClick={() => mark(notice.id)}>Mark as read</button>}
      </li>)}</ul> : <p>No notifications yet.</p>}
      {(page > 1 || notices.data.next) && <div className="pagination">
        <button disabled={!notices.data.previous} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page}</span>
        <button disabled={!notices.data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div>}
    </>}
  </section>;
}
