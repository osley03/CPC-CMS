import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type EvidenceFile = { id: number; filename: string; size: number; state: 'pending' | 'clean' | 'blocked' };
type EvidencePage = { results: EvidenceFile[]; next: string | null; previous: string | null; can_upload: boolean };
const states = { pending: 'Awaiting malware scan', clean: 'Available', blocked: 'Quarantined' };

export function Evidence({ reference, username }: { reference?: string; username: string }) {
  const [page, setPage] = useState(1);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const key = ['evidence', username, reference];
  const endpoint = reference ? 'complaints/' + reference + '/evidence/' : 'complaints/draft-evidence/';
  const list = useQuery({
    queryKey: [...key, page],
    queryFn: () => api<EvidencePage>(endpoint + '?page=' + page),
    refetchInterval: query => query.state.data?.results.some(item => item.state === 'pending') ? 15000 : false,
  });

  async function upload(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    setError('');
    setBusy(true);
    try {
      await api(endpoint, new FormData(form));
      form.reset();
      setPage(1);
      await client.invalidateQueries({ queryKey: key });
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Upload failed.');
    } finally { setBusy(false); }
  }

  async function remove(id: number) {
    setBusy(true); setError("");
    try {
      await api(endpoint + id + "/remove/", {});
      setPage(1);
      await client.invalidateQueries({queryKey: key});
    } catch (err) {setError(err instanceof Error ? err.message : "Unable to remove the staged evidence.");}
    finally {setBusy(false);}
  }

  return <section className="panel workflow">
    <h2>Supporting evidence</h2>
    {(list.error || error) && <p role="alert" className="error">{list.error?.message || error}</p>}
    {list.isPending && <p role="status">Loading evidence…</p>}
    {list.data && <>
      {list.data.results.length ? <ul className="case-entries">{list.data.results.map(file => <li key={file.id}>
        <strong>{file.filename}</strong>
        <p>{Math.ceil(file.size / 1024)} KiB · {states[file.state]}</p>
        {reference && file.state === 'clean' && <a href={'/api/v1/' + endpoint + file.id + '/download/'} download>Download {file.filename}</a>}
        {!reference && <button disabled={busy} onClick={() => remove(file.id)}>Remove {file.filename}</button>}
      </li>)}</ul> : <p>No evidence has been uploaded.</p>}
      {page > 1 || list.data.next ? <div className="pagination">
        <button disabled={!list.data.previous} onClick={() => setPage(page - 1)}>Previous</button>
        <span>Page {page}</span>
        <button disabled={!list.data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div> : null}
      {list.data.can_upload && <form onSubmit={upload}>
        <label>File <input name="file" type="file" accept=".pdf,.png,.jpg,.jpeg" required/></label>
        <small>PDF, PNG or JPEG up to 10 MiB. Downloads become available after scanning.</small>
        <button disabled={busy}>{busy ? 'Uploading…' : 'Upload evidence'}</button>
      </form>}
    </>}
  </section>;
}
