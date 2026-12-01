import { useState, type FormEvent } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { api } from './api';

type Mode = 'verify' | 'reset' | 'recovery-email' | 'verification-email';
const titles: Record<Mode, string> = {
  verify: 'Verify your email', reset: 'Choose a new password',
  'recovery-email': 'Recover your account', 'verification-email': 'Request a verification email',
};

export function AccountRecovery({ mode }: { mode: Mode }) {
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [status, setStatus] = useState('');
  const [error, setError] = useState('');
  const isLink = mode === 'verify' || mode === 'reset';
  const uid = params.get('uid');
  const token = params.get('token');
  const invalidLink = isLink && (!uid || !token);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setBusy(true);
    setError('');
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try {
      const result = await api<{detail: string}>(mode + '/', isLink ? {...values, uid, token} : values);
      setStatus(mode === 'verify' ? 'Email address verified. Redirecting you to sign in…' : result.detail);
      if (isLink) window.history.replaceState(null, '', window.location.pathname);
      if (mode === 'verify') window.setTimeout(() => navigate('/login', {replace: true}), 1600);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'The request failed.');
    } finally { setBusy(false); }
  }

  return <section className="panel narrow">
    <h1>{titles[mode]}</h1>
    {status && <p role="status">{status}</p>}
    {invalidLink && !status && <p role="alert">Open the link from your account email.</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {!status && !invalidLink && <form onSubmit={submit}>
      {!isLink && <label>Email address <input name="email" type="email" autoComplete="email" maxLength={150} required/></label>}
      {mode === 'reset' && <label>New password <input name="password" type="password" autoComplete="new-password" minLength={8} maxLength={256} required/><small>Use 8+ characters with uppercase, lowercase, number and symbol.</small></label>}
      <button disabled={busy}>{mode === 'verify' ? 'Verify address' : mode === 'reset' ? 'Save password' : 'Send email'}</button>
    </form>}
    <div className="actions"><Link to="/login">Return to sign in</Link></div>
  </section>;
}
