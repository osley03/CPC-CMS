import { useQuery, useQueryClient } from '@tanstack/react-query';
import { api } from './api';

type Approval = {id:number; kind:string; reason:string; state:string; requested_by__username:string; decided_by__username?:string; decision_reason:string; created_at:string};
export function Approvals({reference, username}:{reference:string; username:string}) {
  const client=useQueryClient(); const key=['approvals',reference,username];
  const query=useQuery({queryKey:key,queryFn:()=>api<{results:Approval[]}>('complaints/'+reference+'/approvals/')});
  async function submit(event:React.FormEvent<HTMLFormElement>, path:string) { event.preventDefault(); await api(path,Object.fromEntries(new FormData(event.currentTarget))); await client.invalidateQueries({queryKey:key}); event.currentTarget.reset(); }
  return <section className="panel workflow"><h2>Approvals</h2><form onSubmit={e=>void submit(e,'complaints/'+reference+'/approvals/')}><label>Approval type <select name="kind" defaultValue="resolution"><option value="resolution">Resolution decision</option><option value="sensitive">Sensitive handling</option><option value="closure">Complaint closure</option></select></label><label>Reason <textarea name="reason" required maxLength={4000}/></label><button>Request independent approval</button></form>{query.data?.results.map(item=><article key={item.id}><strong>{item.kind.replaceAll('_',' ')} · {item.state}</strong><p>{item.reason}</p><small>Requested by {item.requested_by__username}</small>{item.state==='pending'&&<form onSubmit={e=>void submit(e,'complaints/'+reference+'/approvals/'+item.id+'/decision/')}><label>Decision <select name="state"><option value="approved">Approve</option><option value="rejected">Reject</option></select></label><label>Reason <textarea name="reason" required maxLength={4000}/></label><button>Record decision</button></form>}</article>)}</section>;
}
