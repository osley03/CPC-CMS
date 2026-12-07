export type User = { username: string; roles: string[]; permissions: string[] };
export type Complaint = {
  reference: string; subject: string; supplier: string; description: string;
  requested_remedy: string; province: string; status: string; due_at: string | null; created_at: string; updated_at: string; assigned_administrator: string | null;
};
export type Detail = Complaint & {
  assigned_administrator: string | null;
  can_read_disclosures: boolean; can_read_assessments: boolean; can_read_investigation: boolean; can_disclose: boolean; can_control: boolean; can_access_legal: boolean; can_access_mediation: boolean; can_use_advice: boolean; can_review_advice: boolean;
  actions: string[]; officers: { id: number; username: string }[];
  submission_details: Record<string, string | boolean | null>;
  timeline: { after: string; public_summary: string; created_at: string; note?: string; actor__username?: string; officer__username?: string }[];
};
export type ComplaintPage = { count: number; next: string | null; previous: string | null; results: Complaint[] };
export type Metrics = { total: number; submitted: number; active: number; resolved: number; closed: number; unassigned: number; overdue: number };

const apiBaseUrl = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '');

export async function api<T>(path: string, body?: unknown, method: "POST" | "PATCH" = "POST"): Promise<T> {
  const csrf = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/)?.[1] ?? '';
  const response = await fetch(apiBaseUrl + '/api/v1/' + path, {
    credentials: 'same-origin',
    ...(body === undefined ? {} : {
      method,
      headers: { ...(body instanceof FormData ? {} : { 'Content-Type': 'application/json' }), 'X-CSRFToken': decodeURIComponent(csrf) },
      body: body instanceof FormData ? body : JSON.stringify(body),
    }),
  });
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail ?? (data && Object.values(data).flat().join(' '));
    const requestId = response.headers.get('x-vercel-id');
    const fallback = `The request failed (HTTP ${response.status})${requestId ? `. Reference: ${requestId}` : ''}.`;
    throw new Error(detail || fallback);
  }
  return data as T;
}
