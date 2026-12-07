import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import { api } from './api';

type Item = {id:number; reference:string; subject:string; kind:string; state:string; reason:string; requested_by:string; decision_reason:string; decided_by:string|null; created_at:string};
export function ApprovalsInbox({username}:{username:string}) {
  const result=useQuery({queryKey:['approvals-inbox',username],queryFn:()=>api<{results:Item[]}>('approvals/')});
  return <section className="panel"><div className="section-head"><div><p className="eyebrow">Administrator controls</p><h1>Approvals</h1><p>Review independent decisions requested for complaint resolutions, sensitive handling, and closures.</p></div></div>{result.isPending&&<p>Loading approvals…</p>}{result.error&&<p className="error">{result.error.message}</p>}{result.data?.results.length?<ul className="case-entries">{result.data.results.map(item=><li key={item.id}><span className="status">{item.state}</span><h2><Link to={'/complaints/'+item.reference}>{item.subject}</Link></h2><p>{item.kind.replaceAll('_',' ')} · Requested by {item.requested_by}</p><p>{item.reason}</p>{item.decided_by&&<small>{item.state} by {item.decided_by}: {item.decision_reason}</small>}<small>{new Date(item.created_at).toLocaleString('en-GB')}</small></li>)}</ul>:<p>No approval requests yet.</p>}</section>;
}
