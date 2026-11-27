import { useState, type FormEvent } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { api } from './api';

const provinces = {
  harare: 'Harare', bulawayo: 'Bulawayo', manicaland: 'Manicaland', masvingo: 'Masvingo', midlands: 'Midlands',
  'mash-central': 'Mashonaland Central', 'mash-east': 'Mashonaland East', 'mash-west': 'Mashonaland West',
  'mat-north': 'Matabeleland North', 'mat-south': 'Matabeleland South',
};
function ProvinceOptions() {
  return <>{Object.entries(provinces).map(([value, label]) => <option key={value} value={value}>{label}</option>)}</>;
}
type Profile = {
  email: string; full_name: string; telephone: string; province: string; district: string;
  language: string; preferred_contact: string; workflow_email: boolean;
};

export function AccountProfile({username}: {username: string}) {
  const client = useQueryClient();
  const key = ['profile', username];
  const profile = useQuery({queryKey: key, queryFn: () => api<Profile>('profile/')});
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const values = profile.data;
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true); setError(''); setSaved(false);
    try {
      const result = await api<Profile>('profile/', {...Object.fromEntries(form), workflow_email: form.has('workflow_email')});
      client.setQueryData(key, result);
      setSaved(true);
    } catch (err) {setError(err instanceof Error ? err.message : 'Unable to save profile.');}
    finally {setBusy(false);}
  }
  return <section className="panel narrow">
    <h1>Consumer profile</h1>
    {profile.isPending && <p role="status">Loading profile…</p>}
    {(error || profile.error) && <p role="alert" className="error">{error || profile.error?.message}</p>}
    {saved && <p role="status">Profile saved.</p>}
    {values && <form onSubmit={save}>
      <label>Verified email <input value={values.email} readOnly type="email"/></label>
      <label>Name <input name="full_name" maxLength={180} defaultValue={values.full_name}/></label>
      <label>Zimbabwe telephone <input name="telephone" type="tel" pattern="[+]263[0-9]{8,9}" defaultValue={values.telephone}/></label>
      <label>Province <select name="province" defaultValue={values.province}><option value="">Choose a province</option><ProvinceOptions/></select></label>
      <label>District <input name="district" maxLength={120} defaultValue={values.district}/></label>
      <label>Preferred language <select name="language" defaultValue={values.language}><option value="en">English</option><option value="sn">Shona</option><option value="nd">Ndebele</option></select></label>
      <label>Preferred contact <select name="preferred_contact" defaultValue={values.preferred_contact}><option value="email">Email</option><option value="phone">Telephone</option></select></label>
      <label>Email me about complaint updates <input name="workflow_email" type="checkbox" defaultChecked={values.workflow_email}/></label>
      <button disabled={busy}>Save profile</button>
    </form>}
  </section>;
}

export function AssistedIntake() {
  const navigate = useNavigate();
  const client = useQueryClient();
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  async function save(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    setBusy(true); setError('');
    try {
      const record = await api<{reference: string}>('complaints/assisted-intake/', {...Object.fromEntries(form), consent_confirmed: form.has('consent_confirmed')});
      await Promise.all(['complaints', 'metrics'].map(key => client.invalidateQueries({queryKey: [key]})));
      navigate('/complaints/' + record.reference);
    } catch (err) {setError(err instanceof Error ? err.message : 'Unable to register the complaint.');}
    finally {setBusy(false);}
  }
  return <section className="panel narrow">
    <h1>Register a staff-assisted complaint</h1>
    <form onSubmit={save}>
      <label>Verified consumer email <input name="consumer_email" type="email" maxLength={150} required/></label>
      <label>Intake channel <select name="source"><option value="walk_in">Walk-in</option><option value="telephone">Telephone</option><option value="email">Email</option></select></label>
      <label>Province <select name="province" defaultValue="" required><option value="">Choose a province</option><ProvinceOptions/></select></label>
      <label>Supplier <input name="supplier" maxLength={200} required/></label>
      <label>Subject <input name="subject" maxLength={200} required/></label>
      <label>Description <textarea name="description" maxLength={12000} rows={5} required/></label>
      <label>Requested remedy <textarea name="requested_remedy" maxLength={4000} rows={3} required/></label>
      <label>The consumer authorised this submission <input name="consent_confirmed" type="checkbox" required/></label>
      {error && <p role="alert" className="error">{error}</p>}
      <button disabled={busy}>Register complaint</button>
    </form>
  </section>;
}
