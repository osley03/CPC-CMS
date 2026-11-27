import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api, type User } from './api';

type Recall = {id: number; product: string; manufacturer: string; supplier: string | number; province: string; batch: string; public_notice: string; risk_assessment?: string; status: string; published_at: string | null};
type Page<T> = {results: T[]; next: string | null; previous: string | null};
type Supplier = {id: number; name: string; kind: string};
const provinces = {
  harare: 'Harare', bulawayo: 'Bulawayo', manicaland: 'Manicaland', masvingo: 'Masvingo', midlands: 'Midlands',
  'mash-central': 'Mashonaland Central', 'mash-east': 'Mashonaland East', 'mash-west': 'Mashonaland West',
  'mat-north': 'Matabeleland North', 'mat-south': 'Matabeleland South',
};
function actions(recall: Recall, user: User) {
  if (recall.status === 'proposed' && user.roles.includes('manager')) return ['approve'];
  if (recall.status === 'approved' && user.roles.includes('executive')) return ['publish'];
  if (recall.status !== 'published') return [];
  return [...(user.roles.includes('compliance') ? ['progress'] : []), ...(user.roles.includes('manager') ? ['close'] : [])];
}

export function Recalls({user}: {user?: User}) {
  const [page, setPage] = useState(1);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const path = user ? 'recalls/' : 'recall-alerts/';
  const key = ['recalls', user?.username ?? 'public'];
  const canPropose = user?.roles.includes('compliance') ?? false;
  const recalls = useQuery({queryKey: [...key, page], queryFn: () => api<Page<Recall>>(path + '?page=' + page)});
  const options = useQuery({
    queryKey: ['recall-suppliers', user?.username], queryFn: () => api<Page<Supplier>>('organisations/'), enabled: canPropose,
  });
  const suppliers = options.data?.results.filter(item => item.kind === 'supplier') ?? [];

  async function save(event: FormEvent<HTMLFormElement>, endpoint: string) {
    event.preventDefault();
    const form = event.currentTarget;
    setBusy(true);
    setError('');
    try {
      await api(endpoint, Object.fromEntries(new FormData(form)));
      form.reset();
      await client.invalidateQueries({queryKey: ['recalls']});
    } catch (err) {setError(err instanceof Error ? err.message : 'The recall action failed.');}
    finally {setBusy(false);}
  }
  return <section className="panel">
    <h1>{user ? 'Product recall management' : 'Product recall alerts'}</h1>
    {(recalls.error || error) && <p role="alert" className="error">{recalls.error?.message || error}</p>}
    {recalls.isPending && <p role="status">Loading recalls…</p>}
    {recalls.data && <>
      {recalls.data.results.length ? <div className="case-entries">{recalls.data.results.map(recall => <article key={recall.id} className="panel workflow">
        <span className="status">{recall.status}</span><h2>{recall.product}</h2>
        <p>{recall.manufacturer} · Batch {recall.batch}</p>
        <p className="long-text">{recall.public_notice}</p>
        {recall.risk_assessment && <details><summary>Internal risk assessment</summary><p className="long-text">{recall.risk_assessment}</p></details>}
        {user && actions(recall, user).length > 0 && <form className="workflow" onSubmit={event => save(event, path + recall.id + '/decisions/')}>
          <label>Decision <select name="operation">{actions(recall, user).map(operation => <option key={operation}>{operation}</option>)}</select></label>
          <label>Decision details <textarea name="details" required maxLength={4000}/></label>
          <button disabled={busy}>Record decision</button>
        </form>}
      </article>)}</div> : <p>No recalls are available.</p>}
      {(page > 1 || recalls.data.next) && <div className="pagination">
        <button disabled={!recalls.data.previous} onClick={() => setPage(page - 1)}>Previous</button><span>Page {page}</span>
        <button disabled={!recalls.data.next} onClick={() => setPage(page + 1)}>Next</button>
      </div>}
    </>}
    {canPropose && <form className="workflow" onSubmit={event => save(event, path)}>
      <h2>Propose a recall</h2>
      <label>Product <input name="product" required maxLength={220}/></label>
      <label>Manufacturer <input name="manufacturer" required maxLength={220}/></label>
      <label>Supplier <select name="supplier" required defaultValue=""><option value="">Choose a verified supplier</option>
        {suppliers.map(item => <option key={item.id} value={item.id}>{item.name}</option>)}
      </select></label>
      <label>Province <select name="province">{Object.entries(provinces).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</select></label>
      <label>Batch or serial information <input name="batch" required maxLength={180}/></label>
      <label>Internal risk assessment <textarea name="risk_assessment" required maxLength={12000}/></label>
      <label>Proposed public notice <textarea name="public_notice" required maxLength={12000}/></label>
      <button disabled={busy || suppliers.length === 0}>Submit for approval</button>
    </form>}
  </section>;
}
