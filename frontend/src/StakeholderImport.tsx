import { useState, type FormEvent } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Preview = {valid: number; errors: {row: number; message: string}[]; digest: string; batch?: number};
type Organisation = {id: number; name: string; kind: string};

export function StakeholderImport({organisations, username}: {organisations: Organisation[]; username: string}) {
  const client = useQueryClient();
  const [result, setResult] = useState<Preview | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const data = new FormData(form, (event.nativeEvent as SubmitEvent).submitter);
    if (data.get('confirm') === 'true' && result) data.set('digest', result.digest);
    setBusy(true); setError('');
    try {
      const preview = await api<Preview>('stakeholder-records/import/', data);
      setResult(preview);
      if (preview.batch) {
        form.reset();
        await client.invalidateQueries({queryKey: ['partners', username]});
      }
    } catch (err) {setError(err instanceof Error ? err.message : 'The spreadsheet could not be imported.');}
    finally {setBusy(false);}
  }

  return <details className="workflow">
    <summary>Submit a spreadsheet batch</summary>
    <div className="actions">
      <a href="/api/v1/stakeholder-records/template/?download=csv" download>CSV template</a>
      <a href="/api/v1/stakeholder-records/template/?download=xlsx" download>Excel template</a>
    </div>
    <form className="workflow" onSubmit={submit} onChange={() => setResult(null)}>
      <label>Organisation <select name="organisation" defaultValue="" required><option value="">Choose your organisation</option>
        {organisations.filter(item => item.kind === 'stakeholder').map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>
      <label>Spreadsheet <input name="file" type="file" required accept=".csv,.xlsx"/></label>
      <small>Use the supplied header and province codes, such as harare or mash-west. Up to 250 rows and 1 MiB.</small>
      {error && <p role="alert" className="error">{error}</p>}
      {result && <p role="status">{result.batch ? 'Submitted batch ' + result.batch : result.valid + ' valid rows · ' + result.errors.length + ' rows need attention'}</p>}
      {result?.errors.length ? <ul>{result.errors.map(item => <li key={item.row}>Row {item.row} {item.message}</li>)}</ul> : null}
      <div className="actions">
        <button disabled={busy}>Preview spreadsheet</button>
        {result && !result.batch && result.valid > 0 && !result.errors.length && <button name="confirm" value="true" disabled={busy}>Submit validated batch</button>}
      </div>
    </form>
  </details>;
}
