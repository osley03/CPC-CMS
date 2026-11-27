import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate } from 'react-router-dom';
import { api } from './api';
import { Evidence } from './Evidence';
import { draftPayload, type DraftValues as Values } from './draft-values';

type Draft = { id: string | null; values: Values };
type Field = { name: string; label: string; type?: string; required?: boolean; maxLength?: number; choices?: Record<string, string> };
const provinces = {
  harare: 'Harare', bulawayo: 'Bulawayo', manicaland: 'Manicaland', masvingo: 'Masvingo', midlands: 'Midlands',
  'mash-central': 'Mashonaland Central', 'mash-east': 'Mashonaland East', 'mash-west': 'Mashonaland West',
  'mat-north': 'Matabeleland North', 'mat-south': 'Matabeleland South',
};
const steps: { title: string; fields: Field[] }[] = [
  { title: 'Consumer contact', fields: [
    { name: 'contact_email', label: 'Contact email', type: 'email', required: true, maxLength: 150 },
    { name: 'contact_phone', label: 'Zimbabwe phone number (+263…) ', type: 'tel', maxLength: 13 },
    { name: 'preferred_contact', label: 'Preferred contact method', required: true, choices: { email: 'Email', phone: 'Phone' } },
  ] },
  { title: 'Supplier and location', fields: [
    { name: 'supplier', label: 'Business name', required: true, maxLength: 200 },
    { name: 'trading_name', label: 'Trading name', maxLength: 200 }, { name: 'branch', label: 'Branch', maxLength: 200 },
    { name: 'industry', label: 'Industry', maxLength: 100 }, { name: 'supplier_address', label: 'Address', maxLength: 400 },
    { name: 'province', label: 'Province', required: true, choices: provinces }, { name: 'district', label: 'District', maxLength: 100 },
    { name: 'supplier_email', label: 'Supplier email', type: 'email', maxLength: 254 },
    { name: 'supplier_phone', label: 'Supplier telephone', type: 'tel', maxLength: 30 },
    { name: 'supplier_website', label: 'Supplier website', type: 'url', maxLength: 200 },
  ] },
  { title: 'Complaint details', fields: [
    { name: 'category', label: 'Category', required: true, maxLength: 100 },
    { name: 'subcategory', label: 'Subcategory', maxLength: 100 },
    { name: 'subject', label: 'Subject', required: true, maxLength: 200 },
    { name: 'description', label: 'What happened?', type: 'textarea', required: true, maxLength: 12000 },
    { name: 'incident_date', label: 'Incident date', type: 'date' },
    { name: 'transaction_date', label: 'Transaction date', type: 'date' },
    { name: 'amount', label: 'Transaction amount', type: 'number' },
    { name: 'currency', label: 'Currency', choices: { USD: 'USD', ZWG: 'ZWG', ZAR: 'ZAR' } },
    { name: 'product', label: 'Product or service', maxLength: 180 },
    { name: 'receipt_reference', label: 'Receipt or invoice reference', maxLength: 180 },
    { name: 'location', label: 'Incident location', maxLength: 180 },
  ] },
  { title: 'Previous actions', fields: [
    { name: 'contacted_supplier', label: 'I contacted the supplier', type: 'checkbox' },
    { name: 'previous_contact_date', label: 'Date of previous contact', type: 'date' },
    { name: 'supplier_response', label: 'Supplier response', type: 'textarea', maxLength: 4000 },
    { name: 'prior_actions', label: 'Steps already taken to resolve the dispute', type: 'textarea', maxLength: 4000 },
  ] },
  { title: 'Desired resolution', fields: [
    { name: 'remedy_type', label: 'Remedy type', required: true, choices: { refund: 'Refund', replacement: 'Replacement', repair: 'Repair', compensation: 'Compensation', cancellation: 'Contract cancellation', corrective_action: 'Corrective action', other: 'Other' } },
    { name: 'requested_remedy', label: 'Describe the outcome you are seeking', required: true, type: 'textarea', maxLength: 4000 },
  ] },
  { title: 'Add supporting evidence', fields: [] },
  { title: 'Review and submit', fields: [
    { name: 'privacy_acknowledged', label: 'I acknowledge that the information I submit will be used to review my complaint.', type: 'checkbox', required: true },
    { name: 'accuracy_declared', label: 'I declare that the information provided is accurate to the best of my knowledge.', type: 'checkbox', required: true },
  ] },
];

function WizardForm({ initial, username }: { initial: Draft; username: string }) {
  const [values, setValues] = useState<Values>(initial.values);
  const [step, setStep] = useState(0);
  const [submissionId, setSubmissionId] = useState<string | null>(null);
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);
  const client = useQueryClient();
  const navigate = useNavigate();
  const last = step === steps.length - 1;
  const catalogue = useQuery({queryKey: ['categories'], queryFn: () => api<{name: string}[]>('categories/')});
  const categoryOptions = Object.fromEntries((catalogue.data ?? []).map(item => [item.name, item.name]));
  const current = steps[step];
  const fields = current.fields.map(field => field.name === 'category' ? {...field, choices: categoryOptions} : field);
  const set = (name: string, value: string | boolean | null) => {
    setSubmissionId(null);
    setValues(old => ({ ...old, [name]: value }));
  };

  async function save(operation: 'draft' | 'next' | 'submit') {
    setBusy(true);
    setError('');
    setNotice('');
    try {
      const formatted = draftPayload(values, steps.flatMap(item => item.fields));
      const draft = operation === 'submit' && submissionId
        ? {id: submissionId, values: formatted}
        : await api<Draft>('complaints/draft/', formatted);
      client.setQueryData(['complaint-draft', username], draft);
      if (operation === 'submit') {
        setSubmissionId(draft.id);
        const record = await api<{reference: string}>('complaints/submit-draft/', {id: draft.id});
        await Promise.all(['complaints', 'metrics', 'complaint-draft'].map(query => client.invalidateQueries({queryKey: [query]})));
        navigate('/complaints/' + record.reference);
      } else if (operation === 'next') {
        setStep(step + 1);
      } else {
        setNotice('Draft saved.');
      }
    } catch (err) { setError(err instanceof Error ? err.message : 'The draft could not be saved.'); }
    finally { setBusy(false); }
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    await save(last ? 'submit' : 'next');
  }

  return <section className="panel narrow">
    <Link to="/complaints">My complaints</Link>
    <h1>Lodge a complaint</h1>
    <p>Step {step + 1} of {steps.length}</p>
    <h2>{current.title}</h2>
    {current.title === "Add supporting evidence" && <Evidence username={username}/>}
    {last && <>
      <p>Review your details and confirm the declarations. Files attached to your draft are included with the complaint.</p>
      <dl>{steps.slice(0, -1).flatMap(item => item.fields).filter(field => values[field.name]).map(field =>
        <div key={field.name}><dt>{field.label}</dt><dd>{values[field.name] === true ? 'Yes' : field.choices?.[String(values[field.name])] ?? String(values[field.name])}</dd></div>
      )}</dl>
    </>}
    <form onSubmit={submit} key={current.title}>
      {catalogue.error && fields.some(field => field.name === "category") && <p role="alert" className="error">{catalogue.error.message}</p>}
      {fields.map(field => <label key={field.name}>{field.label}
        {field.type === 'checkbox' ? <input type="checkbox" checked={values[field.name] === true} onChange={e => set(field.name, e.target.checked)} required={field.required}/> :
          field.choices ? <select value={String(values[field.name] ?? '')} onChange={e => set(field.name, e.target.value)} required={field.required}>
            <option value="">Select an option</option>{Object.entries(field.choices).map(([value, label]) => <option key={value} value={value}>{label}</option>)}
          </select> :
          field.type === 'textarea' ? <textarea value={String(values[field.name] ?? '')} rows={4} maxLength={field.maxLength} onChange={e => set(field.name, e.target.value)} required={field.required}/> :
          <input type={field.type ?? 'text'} value={String(values[field.name] ?? '')} onChange={e => set(field.name, e.target.value)} required={field.required}
            maxLength={field.maxLength} step={field.type === 'number' ? '0.01' : undefined} min={field.type === 'number' ? 0 : undefined}
            pattern={field.name === 'contact_phone' ? '[+]263[0-9]{8,9}' : undefined}/>}
      </label>)}
      {error && <p role="alert" className="error">{error}</p>}
      {notice && <p role="status">{notice}</p>}
      <div className="actions">
        {step > 0 && <button type="button" disabled={busy} onClick={() => {setStep(step - 1); setError('');}}>Back</button>}
        <button type="button" disabled={busy} onClick={() => save('draft')}>Save draft</button>
        <button disabled={busy}>{last ? 'Submit complaint' : 'Continue'}</button>
      </div>
    </form>
  </section>;
}

export function ComplaintWizard({ username }: { username: string }) {
  const draft = useQuery({queryKey: ['complaint-draft', username], queryFn: () => api<Draft>('complaints/draft/')});
  if (draft.isPending) return <p role="status">Loading complaint draft…</p>;
  if (draft.isError) return <p role="alert" className="error">{draft.error.message}</p>;
  return <WizardForm initial={draft.data} username={username}/>;
}
