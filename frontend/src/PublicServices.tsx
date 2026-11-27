import { useState, type FormEvent } from 'react';
import { Link, useParams } from 'react-router-dom';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Article = {id: number; slug: string; category: string; language: string; title: string; content: string; published_at: string | null};
type Page<T> = {results: T[]; next: string | null; previous: string | null};
const categories: Record<string, string> = {
  rights: 'Consumer rights', guide: 'Complaint guide', faq: 'Frequently asked questions',
  alert: 'Consumer alerts', about: 'About the platform', assistance: 'Contact and assistance',
  privacy: 'Privacy policy', terms: 'Terms of use', accessibility: 'Accessibility statement',
};
const languages = {en: 'English', sn: 'Shona', nd: 'Ndebele'};
const provinces: Record<string, string> = {
  harare: 'Harare', bulawayo: 'Bulawayo', manicaland: 'Manicaland', masvingo: 'Masvingo',
  midlands: 'Midlands', 'mash-central': 'Mashonaland Central', 'mash-east': 'Mashonaland East',
  'mash-west': 'Mashonaland West', 'mat-north': 'Matabeleland North', 'mat-south': 'Matabeleland South',
};

function Options({ items }: {items: Record<string, string>}) {
  return <>{Object.entries(items).map(([key, label]) => <option key={key} value={key}>{label}</option>)}</>;
}

function Pager({ page, data, change }: {page: number; data: Page<unknown>; change: (page: number) => void}) {
  if (page === 1 && !data.next) return null;
  return <div className="pagination"><button disabled={!data.previous} onClick={() => change(page - 1)}>Previous</button>
    <span>Page {page}</span><button disabled={!data.next} onClick={() => change(page + 1)}>Next</button></div>;
}

export function Resources() {
  const [page, setPage] = useState(1);
  const [filters, setFilters] = useState({search: '', category: '', language: 'en'});
  const params = new URLSearchParams({...filters, page: String(page)});
  const articles = useQuery({queryKey: ['public-articles', params.toString()], queryFn: () => api<Page<Article>>('articles/?' + params)});
  return <section className="panel">
    <h1>Consumer resources</h1>
    <form className="filters" onSubmit={e => {
      e.preventDefault();
      const form = new FormData(e.currentTarget);
      setFilters({search: String(form.get('search')), category: String(form.get('category')), language: String(form.get('language'))});
      setPage(1);
    }}>
      <label>Search <input name="search"/></label>
      <label>Category <select name="category"><option value="">All categories</option><Options items={categories}/></select></label>
      <label>Language <select name="language"><Options items={languages}/></select></label>
      <button>Search</button>
    </form>
    {articles.isPending && <p role="status">Loading resources…</p>}
    {articles.error && <p className="error" role="alert">{articles.error.message}</p>}
    {articles.data && <>
      {articles.data.results.length ? <ul className="case-entries">{articles.data.results.map(article => <li key={article.id}>
        <span className="status">{categories[article.category]}</span>
        <h3><Link to={'/resources/' + article.language + '/' + article.id}>{article.title}</Link></h3>
      </li>)}</ul> : <p>No published resources match your search.</p>}
      <Pager page={page} data={articles.data} change={setPage}/>
    </>}
  </section>;
}

export function ResourceArticle() {
  const {language, id} = useParams();
  const article = useQuery({queryKey: ['article', language, id], queryFn: () => api<Article>('articles/' + id + '/?language=' + language)});
  return <article className="panel">
    <Link to="/resources">Consumer resources</Link>
    {article.isPending && <p role="status">Loading article…</p>}
    {article.error && <p className="error" role="alert">{article.error.message}</p>}
    {article.data && <>
      <h1>{article.data.title}</h1>
      <p className="long-text">{article.data.content}</p>
    </>}
  </article>;
}

export function Editorial({ username }: {username: string}) {
  const [page, setPage] = useState(1);
  const [editing, setEditing] = useState<Article | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const client = useQueryClient();
  const key = ['editorial', username];
  const query = useQuery({queryKey: [...key, page], queryFn: () => api<Page<Article>>('editorial/?page=' + page)});

  async function write(path: string, body: unknown, method: 'POST' | 'PATCH' = 'POST') {
    setBusy(true);
    setError('');
    try {
      await api('editorial/' + path, body, method);
      await Promise.all([client.invalidateQueries({queryKey: key}), client.invalidateQueries({queryKey: ['public-articles']}),
        client.invalidateQueries({queryKey: ['article']})]);
      return true;
    } catch (err) {setError(err instanceof Error ? err.message : 'Unable to save the resource.'); return false;}
    finally {setBusy(false);}
  }

  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = event.currentTarget;
    const values = Object.fromEntries(new FormData(form));
    if (await write(editing ? editing.id + '/' : '', values, editing ? 'PATCH' : 'POST')) {
      form.reset();
      setEditing(null);
    }
  }

  return <section className="panel">
    <h1>Public content management</h1>
    {query.isPending && <p role="status">Loading drafts and publications…</p>}
    {(query.error || error) && <p className="error" role="alert">{query.error?.message || error}</p>}
    {query.data && <>
      {query.data.results.length ? <ul className="case-entries">{query.data.results.map(article => <li key={article.id}>
        <h3>{article.title}</h3><p>{article.published_at ? 'Published' : 'Draft'} · {categories[article.category]}</p>
        <div className="actions">
          {article.published_at ? <button disabled={busy} onClick={() => write(article.id + '/withdraw/', {})}>Withdraw</button> :
            <><button disabled={busy} onClick={() => setEditing(article)}>Edit draft</button>
              <button disabled={busy} onClick={() => write(article.id + '/publish/', {})}>Publish</button></>}
        </div>
      </li>)}</ul> : <p>No articles have been created.</p>}
      <Pager page={page} data={query.data} change={setPage}/>
    </>}
    <form key={editing?.id ?? 'new'} className="workflow" onSubmit={save}>
      <h2>{editing ? 'Edit draft' : 'New draft'}</h2>
      <label>Title <input name="title" required maxLength={220} defaultValue={editing?.title}/></label>
      <label>Slug <input name="slug" required maxLength={120} pattern="[a-zA-Z0-9_-]+" defaultValue={editing?.slug}/></label>
      <label>Category <select name="category" defaultValue={editing?.category}><Options items={categories}/></select></label>
      <label>Language <select name="language" defaultValue={editing?.language}><Options items={languages}/></select></label>
      <label>Content <textarea name="content" required maxLength={30000} rows={10} defaultValue={editing?.content}/></label>
      <button disabled={busy}>Save draft</button>
      {editing && <button type="button" onClick={() => setEditing(null)}>Cancel editing</button>}
    </form>
  </section>;
}

type Report = {
  start: string; end: string; totals: Record<string, number>; cases_with_past_due_task_dates: number;
  surveys: {responses: number; overall: number | null; communication: number | null; resolution: number | null};
  provincial: {province: string; received: number}[]; daily: {day: string; received: number}[];
};

export function Operations({username}: {username: string}) {
  const [filters, setFilters] = useState('');
  const report = useQuery({queryKey: ['operations', username, filters], queryFn: () => api<Report>('reports/operations/?' + filters)});
  return <section className="panel">
    <h1>Operations report</h1>
    <form className="filters" onSubmit={e => {
      e.preventDefault();
      const form = new FormData(e.currentTarget);
      const params = new URLSearchParams();
      for (const [key, value] of form) if (value) params.set(key, String(value));
      setFilters(params.toString());
    }}>
      <label>From <input type="date" name="start"/></label>
      <label>Through <input type="date" name="end"/></label>
      <label>Province <select name="province"><option value="">My authorised scope</option><Options items={provinces}/></select></label>
      <button>Run report</button>
    </form>
    {report.isPending && <p role="status">Calculating report…</p>}
    {report.error && <p role="alert" className="error">{report.error.message}</p>}
    {report.data && <>
      <p>Complaints received {report.data.start} to {report.data.end} · Harare time</p>
      <p>Outcome counts use the current status of complaints received in this period.</p>
      <div className="actions">
        {["csv", "xlsx", "pdf"].map(format => <a className="button" key={format} href={"/api/v1/reports/operations/?" + new URLSearchParams([...new URLSearchParams(filters), ["download", format]])} download>Download {format.toUpperCase()}</a>)}
      </div>
      <div className="metrics">{Object.entries(report.data.totals).map(([label, count]) => <div className="panel" key={label}><span>{label.replaceAll('_', ' ')}</span><strong>{count}</strong></div>)}</div>
      <p>Active cases with past due task dates <strong>{report.data.cases_with_past_due_task_dates}</strong></p>
      <h2>Consumer satisfaction</h2>
      <p>{report.data.surveys.responses} responses · Overall {report.data.surveys.overall?.toFixed(1) ?? '—'} of 5</p>
      <p>Communication {report.data.surveys.communication?.toFixed(1) ?? '—'} of 5 · Resolution {report.data.surveys.resolution?.toFixed(1) ?? '—'} of 5</p>
      <h2>Complaints by province</h2>
      {report.data.provincial.length ? <table><thead><tr><th scope="col">Province</th><th scope="col">Received</th></tr></thead>
        <tbody>{report.data.provincial.map(row => <tr key={row.province}><td>{provinces[row.province]}</td><td>{row.received}</td></tr>)}</tbody></table> : <p>No complaints in this period.</p>}
      {report.data.daily.length > 0 && <details className="workflow"><summary>Daily complaint receipts</summary><table>
        <thead><tr><th scope="col">Date</th><th scope="col">Received</th></tr></thead>
        <tbody>{report.data.daily.map(row => <tr key={row.day}><td>{row.day}</td><td>{row.received}</td></tr>)}</tbody>
      </table></details>}
    </>}
  </section>;
}
