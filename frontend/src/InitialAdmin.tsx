import { useState, type FormEvent } from 'react';
import { Eye, EyeOff, ShieldCheck } from 'lucide-react';
import { api } from './api';

export function InitialAdmin() {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [secret, setSecret] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const values = Object.fromEntries(new FormData(event.currentTarget));
    if (values.password !== values.confirm_password) { setError('Passwords do not match.'); return; }
    setBusy(true); setError('');
    try {
      const result = await api<{totp_secret: string}>('initialize-super-admin/', values);
      setSecret(result.totp_secret);
    } catch (err) { setError(err instanceof Error ? err.message : 'Setup could not be completed.'); }
    finally { setBusy(false); }
  }
  return <section className="panel narrow initial-admin">
    <ShieldCheck size={34}/><h1>Super Administrator setup</h1>
    {!secret ? <><p>This protected screen is disabled after three Super Administrator accounts have been created.</p>
      {error && <p className="error" role="alert">{error}</p>}
      <form onSubmit={submit}>
        <label>Email address <input name="email" type="email" autoComplete="email" maxLength={150} required/></label>
        <label>Password <span className="password-input"><input name="password" type={showPassword ? 'text' : 'password'} autoComplete="new-password" minLength={8} maxLength={256} required/><button type="button" className="password-toggle" onClick={() => setShowPassword(value => !value)} aria-label={showPassword ? 'Hide password' : 'Show password'}>{showPassword ? <EyeOff size={18}/> : <Eye size={18}/>}</button></span><small>Use 8+ characters with uppercase, lowercase, number and symbol.</small></label>
        <label>Confirm password <input name="confirm_password" type={showPassword ? 'text' : 'password'} autoComplete="new-password" minLength={8} maxLength={256} required/></label>
        <label>One-time setup token <input name="bootstrap_token" type="password" autoComplete="off" required/></label>
        <button disabled={busy}>{busy ? 'Creating account…' : 'Create Super Administrator'}</button>
      </form></> : <><h2>Set up your authenticator</h2><p>Copy this key into Google Authenticator, Microsoft Authenticator, or another TOTP app. It is shown only once.</p><code className="totp-secret">{secret}</code><p>After saving the key, go to the sign-in page and enter the six-digit authenticator code.</p></>}
  </section>;
}
