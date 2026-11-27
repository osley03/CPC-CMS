export const roles = {
  consumer: ['Consumer', '/complaints'],
  intake: ['Customer Service Officer', '/complaints'],
  officer: ['Complaints Officer', '/complaints'],
  investigator: ['Investigation Officer', '/complaints'],
  mediator: ['Mediation Officer', '/complaints'],
  supervisor: ['Complaints Supervisor', '/complaints'],
  manager: ['Provincial Manager', '/complaints'],
  legal: ['Legal Officer', '/complaints'],
  compliance: ['Compliance Officer', '/complaints'],
  executive: ['Executive Management', '/reports'],
  supplier: ['Supplier Representative', '/supplier'],
  stakeholder: ['External Stakeholder', '/stakeholders'],
  auditor: ['Auditor', '/administration'],
  administrator: ['System Administrator', '/administration'],
  super_admin: ['Super Administrator', '/administration'],
} as const;

type Role = keyof typeof roles;
const caseRoles: Role[] = ['consumer', 'intake', 'officer', 'investigator', 'mediator', 'supervisor', 'manager', 'legal', 'compliance'];

export const modules: { path: string; label: string; roles?: Role[] }[] = [
  { path: '/complaints', label: 'Complaint workspace', roles: caseRoles },
  { path: '/complaints/new', label: 'New complaint', roles: ['consumer'] },
  { path: '/profile', label: 'Profile', roles: ['consumer'] },
  { path: '/assisted-intake', label: 'Register complaint', roles: ['intake'] },
  { path: '/stakeholders', label: 'Stakeholder records', roles: ['stakeholder', 'intake', 'supervisor'] },
  { path: '/supplier', label: 'Supplier portal', roles: ['supplier'] },
  { path: '/recalls', label: 'Recall management', roles: ['compliance', 'manager', 'executive'] },
  { path: '/escalations', label: 'Task escalations', roles: ['manager', 'supervisor'] },
  { path: '/reports', label: 'Reports', roles: ['manager', 'supervisor', 'executive'] },
  { path: '/administration', label: 'Administration', roles: ['administrator', 'super_admin', 'auditor'] },
  { path: '/editorial', label: 'Public content', roles: ['administrator', 'super_admin'] },
  { path: '/organisations', label: 'Organisations', roles: ['administrator', 'super_admin'] },
  { path: '/legal-templates', label: 'Notice templates', roles: ['super_admin'] },
  { path: '/notifications', label: 'Notifications' },
];

export function workspaceModules(grants: string[]) {
  return modules.filter(module => !module.roles || module.roles.some(role => grants.includes(role)));
}

export function workspaceHome(grants: string[]) {
  const known = Object.keys(roles) as Role[];
  for (const role of known) {
    if (grants.includes(role)) return roles[role][1];
  }
  return '/notifications';
}

export function workspaceTitle(grants: string[]) {
  return (Object.keys(roles) as Role[]).filter(role => grants.includes(role)).map(role => roles[role][0]).join(' · ') || 'Account';
}

export function workspacePath(path: string) {
  const normalized = path.replace(/\/+$/, "") || "/";
  if (normalized === '/complaints/new') return normalized;
  return normalized.startsWith('/complaints/') ? '/complaints' : normalized;
}
