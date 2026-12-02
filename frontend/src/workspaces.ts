export const roles = {
  consumer: ['Consumer', '/dashboard'],
  administrator: ['Administrator', '/dashboard'],
} as const;

type Role = keyof typeof roles;

export const modules: { path: string; label: string; roles?: Role[] }[] = [
  { path: '/dashboard', label: 'Dashboard' },
  { path: '/complaints', label: 'My complaints', roles: ['consumer'] },
  { path: '/complaints/new', label: 'Lodge complaint', roles: ['consumer'] },
  { path: '/messages', label: 'Messages' },
  { path: '/appointments', label: 'Appointments' },
  { path: '/outcomes', label: 'Resolutions & feedback', roles: ['consumer'] },
  { path: '/complaints', label: 'Complaints management', roles: ['administrator'] },
  { path: '/assisted-intake', label: 'Register complaint', roles: ['administrator'] },
  { path: '/tasks', label: 'Tasks & follow-ups', roles: ['administrator'] },
  { path: '/reports', label: 'Reports & analytics', roles: ['administrator'] },
  { path: '/recalls', label: 'Public notices & alerts', roles: ['administrator'] },
  { path: '/editorial', label: 'Content management', roles: ['administrator'] },
  { path: '/organisations', label: 'Supplier registry', roles: ['administrator'] },
  { path: '/legal-templates', label: 'Document templates', roles: ['administrator'] },
  { path: '/administration', label: 'System settings', roles: ['administrator'] },
  { path: '/resources', label: 'Consumer resources' },
  { path: '/notifications', label: 'Notifications' },
  { path: '/profile', label: 'My account' },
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
