import { Link } from 'react-router-dom';
import { KeyRound, ShieldCheck } from 'lucide-react';

export function AdministratorAccess() {
  return <section className="panel narrow administrator-access">
    <ShieldCheck size={34}/><h1>Administrator access</h1>
    <p>Use this area only if you are authorised to administer the Consumer Protection Commission Complaint Management System.</p>
    <div className="admin-access-actions">
      <Link className="button" to="/setup-super-admin"><KeyRound size={18}/>Administrator setup</Link>
      <Link to="/administrator-login">Sign in as an administrator</Link>
    </div>
  </section>;
}
