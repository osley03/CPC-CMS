export const roles = {
  consumer: ['Consumer', '/dashboard'],
  administrator: ['Administrator', '/dashboard'],
} as const;

type Role = keyof typeof roles;

export const modules: { path: string; label: string; group: string; roles?: Role[] }[] = [
  { path: '/dashboard', label: 'Dashboard', group: 'Main' },
  { path: '/complaints/new', label: 'Lodge complaint', group: 'Main', roles: ['consumer'] },
  { path: '/complaints', label: 'My complaints', group: 'Main', roles: ['consumer'] },
  { path: '/complaints', label: 'Complaints management', group: 'Complaint operations', roles: ['administrator'] },
  { path: '/assisted-intake', label: 'Register complaint', group: 'Complaint operations', roles: ['administrator'] },
  { path: '/tasks', label: 'Tasks & follow-ups', group: 'Complaint operations', roles: ['administrator'] },
  { path: '/messages', label: 'Messages', group: 'Communication' },
  { path: '/appointments', label: 'Appointments', group: 'Communication' },
  { path: '/outcomes', label: 'Resolutions & feedback', group: 'Communication', roles: ['consumer'] },
  { path: '/reports', label: 'Reports & analytics', group: 'Institutional oversight', roles: ['administrator'] },
  { path: '/recalls', label: 'Public notices & alerts', group: 'Institutional oversight', roles: ['administrator'] },
  { path: '/editorial', label: 'Content management', group: 'Institutional oversight', roles: ['administrator'] },
  { path: '/organisations', label: 'Supplier registry', group: 'Institutional oversight', roles: ['administrator'] },
  { path: '/legal-templates', label: 'Document templates', group: 'Administration', roles: ['administrator'] },
  { path: '/administration', label: 'System settings', group: 'Administration', roles: ['administrator'] },
  { path: '/resources', label: 'Consumer resources', group: 'Resources' },
  { path: '/notifications', label: 'Notifications', group: 'Resources' },
];

export function workspaceModules(grants: string[]) {
  return modules.filter(module => !module.roles || module.roles.some(role => grants.includes(role)));
}

export function workspaceHome(grants: string[]) {
  return grants.some(role => role === 'consumer' || role === 'administrator') ? '/dashboard' : '/notifications';
}

export function workspaceTitle(grants: string[]) {
  return grants.includes('administrator') ? 'Administrator portal' : 'Consumer portal';
}

export function workspacePath(path: string) {
  const normalized = path.replace(/\/+$/, '') || '/';
  if (normalized === '/complaints/new') return normalized;
  return normalized.startsWith('/complaints/') ? '/complaints' : normalized;
}
